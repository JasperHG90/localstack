"""Run the whole system on this machine against its fakes. Run it with `just test-local`."""

import base64
import hmac
import json
import os
import subprocess
import time
import unittest
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

PROJECT = f"cm-{uuid.uuid4().hex[:8]}"
AGENTS = ("analyst", "diagnostician", "maintainer", "orchestrator")


def run(*args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, check=False, capture_output=True, text=True, timeout=600, env=os.environ | env
    )  # fmt: skip


def just(*args: str, project: str = PROJECT, **env: str) -> str:
    result = run("just", f"project={project}", *args, **env)
    if result.returncode:
        raise AssertionError(f"just {' '.join(args)}\n{result.stdout}{result.stderr}")
    return result.stdout


def config(mode: str) -> dict:
    # A DRY_RUN in the operator's shell must not reach the agents.
    result = run("just", f"mode={mode}", "_config", DRY_RUN="")
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def tasks_from_orchestrator(agent: str, project: str = PROJECT) -> int:
    logs = just("logs", "--no-log-prefix", agent, project=project)
    lines = [json.loads(line) for line in logs.splitlines() if line.startswith("{")]
    return sum(
        line["msg"] == "task" and line["caller"] == "orchestrator" for line in lines
    )


def tearDownModule() -> None:
    just("down", "-v")


class TestLocalQuestionGetsAnAnswer(unittest.TestCase):
    def test(self) -> None:
        answer = just("ask", "why does web restart?", "diagnostician")
        self.assertIn("web was killed: out of memory", answer)

        networks = config("fakes")["networks"]
        self.assertTrue(all(network["internal"] for network in networks.values()))
        for agent in AGENTS:
            with self.subTest(agent=agent):
                self.check_limits(agent)

    def check_limits(self, agent: str) -> None:
        container = f"{PROJECT}-{agent}-1"
        found = json.loads(run("docker", "inspect", container).stdout)[0]
        host = found["HostConfig"]
        self.assertTrue(host["ReadonlyRootfs"])
        self.assertEqual(host["CapDrop"], ["ALL"])
        self.assertEqual(host["SecurityOpt"], ["no-new-privileges"])
        self.assertEqual(
            list(found["NetworkSettings"]["Networks"]), [f"{PROJECT}_agents"]
        )
        filters = run(
            "docker", "run", "--rm", f"--pid=container:{container}",
            "cluster-maintainer-peer:local", "filters",
        ).stdout  # fmt: skip
        # Docker loads one seccomp filter and the program adds its own. Landlock
        # shows nowhere from outside: `just test-sandbox` attacks it.
        self.assertEqual(set(filters.split()), {"2"}, filters)


class TestLocalCheckPrintsWhatItWouldFile(unittest.TestCase):
    def test(self) -> None:
        printed = just("check")
        for want in (
            "would open a draft pull request from cluster-maintainer/alloy-1.1.0\n"
            "Title: Update alloy from 1.0.0 to 1.1.0\n\n"
            "Alloy 1.1.0 fixes a leak when a log file is rotated.\n",
            "File: deployments/infrastructure/services/alloy.hcl, from line 2\n"
            '- image = "grafana/alloy:v1.0.0"\n+ image = "grafana/alloy:v1.1.0"\n',
            "would file an issue\nTitle: Upgrade Nomad from 1.0.0 to 1.1.0\n\n"
            "Nomad 1.1.0 removes a field that some clients read.\n",
        ):
            self.assertIn(want, printed)
        self.assertNotIn("GitHub got a write", just("logs", "fakes"))


class TestOtherGitHubAddressNeedsDryRun(unittest.TestCase):
    def test(self) -> None:
        just("up")
        started = run(
            "docker", "compose", "-p", PROJECT, "-f", "compose.yaml", "run", "--rm", "-T",
            "-e", "DRY_RUN=", "maintainer", "check", LOCAL_GROUP=str(os.getgid()),
        )  # fmt: skip
        self.assertEqual(started.returncode, 1, started.stdout + started.stderr)
        self.assertIn("only when DRY_RUN is set", started.stdout)
        self.assertNotIn("GitHub got a write", just("logs", "fakes"))


class TestLiveModeIsDryAndApart(unittest.TestCase):
    def test(self) -> None:
        live, fakes = config("live"), config("fakes")
        maintainer = live["services"]["maintainer"]["environment"]
        self.assertEqual(maintainer["DRY_RUN"], "1")
        self.assertEqual(maintainer["GITHUB_API_URL"], "https://api.github.com")
        self.assertEqual(
            maintainer["GITHUB_ARCHIVE_URL"], "https://codeload.github.com"
        )
        self.assertNotIn("fakes", live["services"])
        for name, service in live["services"].items():
            with self.subTest(service=name):
                self.assertNotIn("fake", json.dumps(service.get("environment", {})))
                self.assertNotIn("local/fakes", json.dumps(service["volumes"]))
        self.assertNotEqual(
            live["volumes"]["memory"]["name"], fakes["volumes"]["memory"]["name"]
        )


class TestLocalOrchestratorGetsADiagnosis(unittest.TestCase):
    def test(self) -> None:
        answer = just("ask", "why does web restart?", "orchestrator")
        self.assertIn("web was killed: out of memory", answer)
        self.assertGreater(tasks_from_orchestrator("diagnostician"), 0)


class TestLocalOrchestratorRunsACheck(unittest.TestCase):
    def test(self) -> None:
        answer = just("ask", "check for updates", "orchestrator")
        self.assertIn("started. Ask for the result later", answer)
        deadline = time.monotonic() + 60
        while True:
            answer = just("ask", "what was the result?", "orchestrator")
            if "is still running" not in answer or time.monotonic() > deadline:
                break
        self.assertIn("Items it would have filed: 2.", answer)
        self.assertNotIn("Upgrade Nomad", answer)
        self.assertGreater(tasks_from_orchestrator("maintainer"), 0)
        printed = just("logs", "--no-log-prefix", "maintainer")
        self.assertIn("Title: Update alloy from 1.0.0 to 1.1.0", printed)
        self.assertIn("Title: Upgrade Nomad from 1.0.0 to 1.1.0", printed)
        self.assertNotIn("GitHub got a write", just("logs", "fakes"))
        # The orchestrator looks for the end of the check every 30 seconds.
        report = "- Update alloy from 1.0.0 to 1.1.0\n- Issue about nomad\n"
        while report not in (got := just("logs", "--no-log-prefix", "fakes")):
            self.assertLess(time.monotonic(), deadline + 60, got)
            time.sleep(2)
        self.assertEqual(got.count("Hermes got a report on cluster-maintainer\n"), 1)


class TestLocalAlertGivesOneDiagnosis(unittest.TestCase):
    REPORT = "Hermes got a report on cluster-diagnostician\n"

    def test(self) -> None:
        just("up")
        before = self.hermes().count(self.REPORT)
        # Each run is another alert, since one alert starts one diagnosis in four hours.
        node = f"node-{uuid.uuid4().hex[:8]}"
        for status in ("firing", "firing", "resolved"):
            self.assertIn(
                "firing" if status == "resolved" else "taken",
                self.alert(f"[{status}] NodeDown\n[critical] [node] Node {node} is DOWN."),
            )
        # The diagnostician waits two minutes for other alerts.
        deadline = time.monotonic() + 180
        while self.hermes().count(self.REPORT) == before:
            self.assertLess(time.monotonic(), deadline, self.hermes())
            time.sleep(2)
        got = self.hermes()
        self.assertEqual(got.count(self.REPORT), before + 1)
        self.assertIn(
            f"- NodeDown: Node {node} is DOWN.\n\n"
            "Cause: This answer comes from a fake model.\n\nNext step: Nothing.",
            got,
        )
        self.assertNotIn("cluster-maintainer\nDiagnosis", got)

        self.assertIn("200 OK", self.post("cluster-diagnostician"))
        self.assertIn("404 Not Found", self.post("cluster-maintainer"))

    def hermes(self) -> str:
        return just("logs", "--no-log-prefix", "fakes")

    def alert(self, text: str) -> str:
        result = run(
            "docker", "compose", "-p", PROJECT, "-f", "compose.yaml", "run", "--rm", "-T",
            "ask", "ask", "http://diagnostician:8080/", "/secrets/openobserve-token", text,
            LOCAL_GROUP=str(os.getgid()),
        )  # fmt: skip
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def post(self, route: str) -> str:
        """Signed with the diagnostician's secret."""
        secret = Path("local/fakes/diagnostician/report-secret").read_bytes().strip()
        body, now = '{"text": "signed by the test"}', str(int(time.time()))
        mac = hmac.new(secret, f"test.{now}.{body}".encode(), "sha256").digest()
        signature = base64.b64encode(mac).decode()
        result = run(
            "docker", "run", "--rm", f"--network={PROJECT}_outside", "alpine",
            "wget", "-S", "-O-", "--header=webhook-id: test", f"--header=webhook-timestamp: {now}",
            f"--header=webhook-signature: v1,{signature}", f"--post-data={body}",
            f"http://fakes:8000/webhooks/{route}",
        )  # fmt: skip
        return result.stdout + result.stderr


class TestLocalOrchestratorChecksOnSchedule(unittest.TestCase):
    def test(self) -> None:
        project = f"{PROJECT}-schedule"
        self.addCleanup(just, "down", "-v", project=project)
        # Far enough ahead for the programs to start first.
        at = datetime.now(UTC).replace(second=0) + timedelta(minutes=2)
        just("up", project=project, CHECK_AT=at.strftime("%a %H:%M"))
        self.assertLess(datetime.now(UTC), at, "the programs started too late")
        self.assertEqual(tasks_from_orchestrator("maintainer", project), 0)
        time.sleep((at + timedelta(minutes=1) - datetime.now(UTC)).total_seconds())
        self.assertEqual(tasks_from_orchestrator("maintainer", project), 1)


class TestLocalAnalystReportsOnSchedule(unittest.TestCase):
    REPORT = "Hermes got a report on cluster-analyst\nAI traces, 24 hours to "

    def test(self) -> None:
        project = f"{PROJECT}-traces"
        self.addCleanup(just, "down", "-v", project=project)
        at = datetime.now(UTC).replace(second=0) + timedelta(minutes=2)
        just("up", project=project, REPORT_AT=at.strftime("%H:%M"))
        self.assertLess(datetime.now(UTC), at, "the programs started too late")
        self.assertNotIn(self.REPORT, just("logs", "fakes", project=project))
        time.sleep((at + timedelta(minutes=1) - datetime.now(UTC)).total_seconds())
        got = just("logs", "--no-log-prefix", "fakes", project=project)
        self.assertEqual(got.count(self.REPORT), 1, got)
        answer = just(
            "ask", "what did you report?", "analyst", project=project, REPORT_AT=at.strftime("%H:%M")
        )  # fmt: skip
        self.assertIn("This answer comes from a fake model", answer)


class TestNoAgentHoldsAnotherCallersToken(unittest.TestCase):
    """An agent may read its whole folder, so nothing there may open another agent's
    door under any name but its own."""

    def test(self) -> None:
        just("_credentials")
        folder = Path("local/fakes")
        for agent in AGENTS:
            held = "\n".join(f.read_text() for f in (folder / agent).iterdir())
            for other in set(AGENTS) - {agent}:
                for line in (folder / other / "callers").read_text().splitlines():
                    name, token = line.split(":")
                    with self.subTest(agent=agent, other=other, caller=name):
                        self.assertEqual(token in held, name == agent)


class TestOrchestratorProxyListsOnlyItsHosts(unittest.TestCase):
    def test(self) -> None:
        for mode, model in (
            ("fakes", "fakes:8000"),
            ("live", "agentgateway.lab.orangecluster.nl:443"),
        ):
            with self.subTest(mode=mode):
                services = config(mode)["services"]
                proxy = services["orchestrator-proxy"]["environment"]
                self.assertEqual(
                    set(proxy["ALLOWED_HOSTS"].split(",")),
                    {"diagnostician:8080", "maintainer:8080", model},
                )
                mounts = {
                    name
                    for name, service in services.items()
                    for volume in service.get("volumes", [])
                    if volume["source"] == "orchestrator-proxy"
                }
                self.assertEqual(mounts, {"orchestrator", "orchestrator-proxy"})


if __name__ == "__main__":
    unittest.main()
