"""Run the whole system on this machine against its fakes. Run it with `just test-local`."""

import json
import os
import subprocess
import unittest
import uuid

PROJECT = f"cm-{uuid.uuid4().hex[:8]}"
AGENTS = ("diagnostician", "maintainer")


def run(*args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, check=False, capture_output=True, text=True, timeout=600, env=os.environ | env
    )  # fmt: skip


def just(*args: str, **env: str) -> str:
    result = run("just", f"project={PROJECT}", *args, **env)
    if result.returncode:
        raise AssertionError(f"just {' '.join(args)}\n{result.stdout}{result.stderr}")
    return result.stdout


def config(mode: str) -> dict:
    # A DRY_RUN in the operator's shell must not reach the agents.
    result = run("just", f"mode={mode}", "_config", DRY_RUN="")
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def tearDownModule() -> None:
    just("down", "-v")


class TestLocalQuestionGetsAnAnswer(unittest.TestCase):
    def test(self) -> None:
        answer = just("ask", "why does web restart?")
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


if __name__ == "__main__":
    unittest.main()
