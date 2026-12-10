"""OpenObserve's gen_ai agent mapping lives in git and a script pushes it on every apply.

Loop ticket `llm-traces-sessions-agents`. The mapping names the span field
OpenObserve reads an agent from at ingest, so each Bifrost virtual key shows as
its own agent. The API facts the fake below copies come from
spike:llm-traces-sessions-agents/4 against OpenObserve Enterprise v1.2.0: GET
returns all four keys, empty lists on a fresh org, and PUT replaces all four.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
MAPPING = APPS / "openobserve" / "gen_ai" / "agent_mapping.json"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_genai_settings.sh"
MAPPING_API = "/api/default/settings/gen_ai/agent_mapping"

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"

FRESH: dict[str, list[str]] = {
    "agent_name_fields": [],
    "agent_id_fields": [],
    "env_fields": [],
    "version_fields": [],
}


def _mapping() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(MAPPING.read_text())
    return loaded


def test_mapping_file_holds_exactly_the_four_keys() -> None:
    assert set(_mapping()) == set(FRESH)


def test_mapping_file_reads_the_agent_from_the_virtual_key_name() -> None:
    mapping = _mapping()
    assert mapping["agent_name_fields"] == ["bifrost.virtual_key.name"]
    assert mapping["agent_id_fields"] == []
    assert mapping["env_fields"] == []
    assert mapping["version_fields"] == []


# ---- the Terraform that runs the push ----


def _block(text: str, header: str) -> str:
    match = re.search(header, text, re.M)
    if not match:
        pytest.fail(f"no block matching {header!r}")
    start = text.index("{", match.start())
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start + 1 : i]
    pytest.fail(f"block {header!r} never closes")


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    runs = [
        m.group(1)
        for m in re.finditer(r'^resource "terraform_data" "(\w+)"', services, re.M)
        if "openobserve_push_genai_settings.sh"
        in _block(services, rf'^resource "terraform_data" "{m.group(1)}"')
    ]
    assert len(runs) == 1, f"terraform_data blocks running the push script: {runs}"
    return _block(services, rf'^resource "terraform_data" "{runs[0]}"')


def test_terraform_push_runs_on_every_apply_and_only_on_timestamp() -> None:
    triggers = re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", _push_resource(), re.M)
    assert triggers == ["timestamp()"]
    assert "input" not in _push_resource()


def test_terraform_push_waits_for_the_openobserve_job() -> None:
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _push_resource())
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_terraform_provisioner_passes_the_root_login_and_the_mapping_file() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_genai_settings.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "openobserve/gen_ai/agent_mapping.json" in provisioner


# ---- the push script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line. The curl
# stand-in answers like OpenObserve v1.2.0: 401 unless the root login came in
# on stdin, and the mapping stored whole by a PUT and echoed by a GET.
_STUB = r"""#!__PYTHON__
import json, os, sys
from pathlib import Path
from urllib.parse import urlsplit

state = Path(os.environ["STUB_STATE"])
name = Path(sys.argv[0]).name
with (state / "argv.jsonl").open("a") as log:
    log.write(json.dumps([name, *sys.argv[1:]]) + "\n")
args = sys.argv[1:]

if name == "vault":
    fields = {
        "-field=email": os.environ["STUB_EMAIL"],
        "-field=password": os.environ["STUB_PASSWORD"],
    }
    print(next(v for k, v in fields.items() if k in args))
elif name == "curl":
    url = next(a for a in args if a.startswith("http"))
    path = urlsplit(url).path
    if path == "/healthz":
        sys.exit(0)
    config = sys.stdin.read() if "-K" in args else ""
    login = f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"'
    if login not in config:
        sys.exit(22)
    method = args[args.index("-X") + 1] if "-X" in args else "GET"
    body = None
    if "--data" in args:
        data = args[args.index("--data") + 1]
        body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
    with (state / "requests.jsonl").open("a") as log:
        log.write(json.dumps({"method": method, "path": path, "body": body}) + "\n")
    if path != "/api/default/settings/gen_ai/agent_mapping":
        sys.exit(22)
    if method == "PUT":
        (state / "mapping.json").write_text(json.dumps(body))
    print((state / "mapping.json").read_text())
"""


class _Fake:
    def __init__(self, tmp_path: Path) -> None:
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        for directory in (self.bin, self.state):
            directory.mkdir()
        self.seed(FRESH)
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)

    def seed(self, stored: dict[str, Any]) -> None:
        (self.state / "mapping.json").write_text(json.dumps(stored))

    def run(self) -> subprocess.CompletedProcess[str]:
        for log in ("requests.jsonl", "argv.jsonl"):
            (self.state / log).unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "STUB_STATE": str(self.state),
            "STUB_EMAIL": ROOT_EMAIL,
            "STUB_PASSWORD": ROOT_PASSWORD,
        }
        return subprocess.run(
            [
                "bash",
                str(PUSH_SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                str(MAPPING),
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def requests(self, method: str) -> list[dict[str, Any]]:
        path = self.state / "requests.jsonl"
        lines = path.read_text().splitlines() if path.exists() else []
        return [r for r in map(json.loads, lines) if r["method"] == method]


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def test_push_puts_the_whole_file_once_on_a_fresh_org(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert [r["path"] for r in fake.requests("GET")] == [MAPPING_API]
    [put] = fake.requests("PUT")
    assert put["path"] == MAPPING_API
    assert put["body"] == _mapping()


def test_push_puts_the_whole_file_when_the_stored_mapping_is_missing(fake: _Fake) -> None:
    fake.seed({})
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [put] = fake.requests("PUT")
    assert put["body"] == _mapping()


def test_push_puts_the_whole_file_when_one_key_differs(fake: _Fake) -> None:
    fake.seed({**_mapping(), "env_fields": ["deployment.environment"]})
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [put] = fake.requests("PUT")
    assert put["body"] == _mapping()


def test_push_sends_no_put_when_the_stored_mapping_matches(fake: _Fake) -> None:
    fake.seed(dict(reversed(list(_mapping().items()))))
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert fake.requests("GET")
    assert not fake.requests("PUT")


def test_push_keeps_the_root_password_off_command_lines_and_output(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert fake.requests("PUT")
    argv = (fake.state / "argv.jsonl").read_text()
    assert ROOT_PASSWORD not in argv
    assert ROOT_PASSWORD not in result.stdout
    assert ROOT_PASSWORD not in result.stderr
