"""Try to break out of the built images. Run it with `just test-sandbox`.

TAG picks the images, and DOCKER_HOST the machine: `just test-sandbox-on`.
"""

import os
import subprocess
import unittest
import uuid

RUN = uuid.uuid4().hex[:8]
TAG = os.environ.get("TAG", "local")
NETWORK = f"cm-{RUN}"
SECRETS, FORBIDDEN = f"cm-{RUN}-secrets", f"cm-{RUN}-forbidden"
WITH_MEMORY = ("diagnostician", "analyst")
PROGRAMS = (*WITH_MEMORY, "maintainer")

# What a deployment must give each program, and nothing more.
LIMITS = [
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--memory=512m",
]
SETTINGS = {
    "both": {
        "LISTEN_ADDR": ":8080",
        "PUBLIC_URL": "http://agent.test",
        "CALLERS_FILE": "/secrets/callers",
        "MODEL_URL": "http://peer:8000/v1",
        "MODEL": "m",
        "GATEWAY_TOKEN_FILE": "/secrets/token",
        "PROXY_SOCKET": "/sock/proxy",
    },
    "diagnostician": {
        "EMBEDDING_MODEL": "e",
        "MEMORY_DIR": "/data",
        "OPENOBSERVE_URL": "http://peer:8000",
        "OPENOBSERVE_LOGIN_FILE": "/secrets/login",
        "REPORT_URL": "http://peer:8000",
        "REPORT_SECRET_FILE": "/secrets/token",
    },
    "analyst": {
        "EMBEDDING_MODEL": "e",
        "MEMORY_DIR": "/data",
        "OPENOBSERVE_URL": "http://peer:8000",
        "OPENOBSERVE_LOGIN_FILE": "/secrets/login",
        "REPORT_AT": "05:00",
        "REPORT_URL": "http://peer:8000",
        "REPORT_SECRET_FILE": "/secrets/token",
    },
    "maintainer": {"GITHUB_REPO": "me/lab", "GITHUB_TOKEN_FILE": "/secrets/token"},
    "orchestrator": {
        "DIAGNOSTICIAN_URL": "http://peer:8000",
        "DIAGNOSTICIAN_TOKEN_FILE": "/secrets/token",
        "MAINTAINER_URL": "http://peer:8000",
        "MAINTAINER_TOKEN_FILE": "/secrets/token",
        "CHECK_AT": "Mon 06:00",
        "REPORT_URL": "http://peer:8000",
        "REPORT_SECRET_FILE": "/secrets/token",
    },
}


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["docker", *args],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=300,
    )
    if check and result.returncode:
        raise AssertionError(f"docker {' '.join(args)}\n{result.stdout}")
    return result


def image(name: str) -> str:
    return f"cluster-maintainer-{name}:{TAG}"


def setUpModule() -> None:
    unittest.addModuleCleanup(clean)
    docker("network", "create", NETWORK)
    volumes = ["-v", f"{SECRETS}:/secrets", "-v", f"{FORBIDDEN}:/forbidden"]
    docker("run", "--rm", "--user=0", *volumes, image("peer"), "prepare")
    for name in ("peer", "other"):
        start(name, "-v", f"{SECRETS}:/secrets:ro", image("peer"), "serve")


def clean() -> None:
    containers = docker("ps", "-aq", f"--filter=label=run={RUN}").stdout.split()
    if containers:
        docker("rm", "-f", *containers)
    volumes = docker("volume", "ls", "-q", f"--filter=name=cm-{RUN}").stdout.split()
    if volumes:
        docker("volume", "rm", *volumes)
    docker("network", "rm", NETWORK, check=False)


def start(name: str, *args: str) -> str:
    container = f"cm-{RUN}-{name}"
    common = [f"--name={container}", f"--label=run={RUN}", f"--network={NETWORK}"]
    docker("run", "-d", *common, f"--network-alias={name}", *args)
    return container


def program_args(program: str) -> list[str]:
    """The options both the attacks and the real program run with."""
    args = [
        *LIMITS,
        "-v",
        f"{SECRETS}:/secrets:ro",
        "-v",
        f"cm-{RUN}-{program}-proxy:/sock:ro",
    ]
    if program in WITH_MEMORY:
        args += ["-v", f"cm-{RUN}-{program}-data:/data"]
    return args


class ImageTest(unittest.TestCase):
    def attack(
        self, program: str, attack: str, test: str = "TestInsideTheImage"
    ) -> None:
        binary = "/memory" if attack == "memory" else "/attack"
        with self.subTest(program=program, attack=attack):
            result = docker(
                "run", "--rm", f"--network={NETWORK}", f"--label=run={RUN}", *program_args(program),
                "-v", f"{FORBIDDEN}:/forbidden:ro", "--tmpfs=/tmp:mode=1777",
                "-e", f"SANDBOX_ATTACK={attack}", f"--entrypoint={binary}", image(f"{program}-attack"),
                "-test.v", f"-test.run=^{test}$",
                check=False,
            )  # fmt: skip
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn(f"--- PASS: {test}", result.stdout)

    def settings(self, program: str) -> list[str]:
        env = SETTINGS["both"] | SETTINGS[program]
        return [arg for name, value in env.items() for arg in ("-e", f"{name}={value}")]

    def refuses_faults(self, program: str, *command: str) -> None:
        expected = {
            "landlock-missing": "this kernel has no Landlock",
            "landlock-2": "this kernel has Landlock ABI 2, and the sandbox needs Landlock ABI 3",
            "seccomp-refused": "the seccomp filter was not loaded",
        }
        for fault, message in expected.items():
            with self.subTest(command=command, fault=fault):
                result = docker(
                    "run", "--rm", f"--label=run={RUN}", *program_args(program), *self.settings(program),
                    "--entrypoint=/peer", image(f"{program}-attack"), "kernel", fault, *command,
                    check=False,
                )  # fmt: skip
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(message, result.stdout)
                self.assertNotIn('"started"', result.stdout)


class TestImageRefusesFilesAndProcesses(ImageTest):
    def test(self) -> None:
        for program in PROGRAMS:
            self.attack(program, "files")


class TestImageRefusesDirectConnections(ImageTest):
    def test(self) -> None:
        for program in PROGRAMS:
            for attack in ("connections", "fastopen"):
                self.attack(program, attack)


class TestProxyAllowsOnlyTheListedHosts(ImageTest):
    def test(self) -> None:
        for program in PROGRAMS:
            volume = f"cm-{RUN}-{program}-proxy:/sock"
            hosts = "ALLOWED_HOSTS=peer:8000,peer:8443"
            socket = f"PROXY_SOCKET={SETTINGS['both']['PROXY_SOCKET']}"
            proxy = start(
                f"{program}-proxy",
                *LIMITS,
                "-v",
                volume,
                "-e",
                hosts,
                "-e",
                socket,
                image("proxy"),
            )
            self.attack(program, "proxy")
            with self.subTest(program=program, attack="none, the real program"):
                container = start(
                    program,
                    *program_args(program),
                    *self.settings(program),
                    image(program),
                )
                # Left running, it would keep the memory locked for the next test.
                self.addCleanup(docker, "rm", "-f", container)
                url = f"http://{program}:8080/"
                asked = docker(
                    "run",
                    "--rm",
                    f"--network={NETWORK}",
                    image("peer"),
                    "ask",
                    url,
                    "operator",
                    "hello",
                )
                self.assertTrue(asked.stdout.startswith("200 "), asked.stdout)
                # Docker loads one filter and the program adds its own.
                filters = docker(
                    "run",
                    "--rm",
                    f"--pid=container:{container}",
                    image("peer"),
                    "filters",
                ).stdout
                self.assertEqual(set(filters.split()), {"2"}, filters)
                if program in WITH_MEMORY:
                    self.assertIn("the model says all is well", asked.stdout)
                else:
                    # It asks GitHub first, which this proxy does not list.
                    self.assertIn("api.github.com:443", docker("logs", proxy).stdout)


class TestMemoryWorksInTheImage(ImageTest):
    def test(self) -> None:
        for program in WITH_MEMORY:
            self.attack(program, "memory", "TestMemoryInsideTheImage")


class TestRefusesToStartWithoutItsLimits(ImageTest):
    def test(self) -> None:
        self.refuses_faults("diagnostician", "/diagnostician")
        self.refuses_faults("analyst", "/analyst")
        self.refuses_faults("maintainer", "/maintainer")
        self.refuses_faults("maintainer", "/maintainer", "check")


class TestOrchestratorImageHoldsItsLimits(ImageTest):
    def test(self) -> None:
        for attack in ("files", "connections", "fastopen"):
            self.attack("orchestrator", attack)
        self.refuses_faults("orchestrator", "/orchestrator")


if __name__ == "__main__":
    unittest.main()
