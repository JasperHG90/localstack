"""OpenObserve keeps custom role fulladmin, which Vault group fulladmin maps to.

Loop ticket `openobserve-dex-signin`. With O2_MAP_GROUP_TO_ROLE on, a Vault
group reaches only a custom role of the same name, and the built-in admin is
out of reach for an SSO user (spike:openobserve-enterprise/10). So a script
run on every apply creates `fulladmin` when missing and grants it AllowAll on
every resource type the API lists. The API facts the fake below copies come
from spike:openobserve-dex-signin/1: GET roles lists names, GET resources lists
objects with a `key`, and granting a set the role already holds answers 200.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_admin_role.sh"
ROLE = "fulladmin"
RESOURCES = ["alert", "dashboard", "stream", "user", "role"]

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"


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


# ---- the Terraform that runs the push ----


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    return _block(services, r'^resource "terraform_data" "openobserve_admin_role"')


def test_push_runs_on_every_apply_after_the_openobserve_job() -> None:
    resource = _push_resource()
    assert re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", resource, re.M) == ["timestamp()"]
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", resource)
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_push_names_the_role_the_vault_group_carries() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_admin_role.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "vault_identity_group" not in provisioner
    assert f'"{ROLE}"' in provisioner
    identity = (REPO_ROOT / "deployments" / "infrastructure" / "identity.tf").read_text()
    group = _block(identity, rf'^resource "vault_identity_group" "{ROLE}"')
    assert re.search(rf'name\s*=\s*"{ROLE}"', group)


# ---- the script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line.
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
    if f'user = "{os.environ["STUB_EMAIL"]}:{os.environ["STUB_PASSWORD"]}"' not in config:
        sys.exit(22)
    method = args[args.index("-X") + 1] if "-X" in args else "GET"
    if method != "GET" and os.environ.get("STUB_REFUSE"):
        sys.exit(22)
    body = None
    if "--data" in args:
        data = args[args.index("--data") + 1]
        body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
    with (state / "requests.jsonl").open("a") as log:
        log.write(json.dumps({"method": method, "path": path, "body": body}) + "\n")
    roles = json.loads((state / "roles.json").read_text())

    def answer(reply):
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.exit(0)

    if path == "/api/default/roles" and method == "GET":
        answer(sorted(roles))
    if path == "/api/default/roles" and method == "POST":
        roles[body["role"]] = []
        (state / "roles.json").write_text(json.dumps(roles))
        answer({"code": 200})
    if path == "/api/default/resources":
        listed = json.loads(os.environ["STUB_RESOURCES"])
        answer([{"key": k, "order": i} for i, k in enumerate(listed)])
    if path.startswith("/api/default/roles/") and method == "PUT":
        role = path.rsplit("/", 1)[1]
        if role not in roles:
            sys.exit(22)
        held = {json.dumps(a, sort_keys=True) for a in roles[role] + body["add"]}
        roles[role] = [json.loads(a) for a in sorted(held)]
        (state / "roles.json").write_text(json.dumps(roles))
        answer({"code": 200})
    sys.exit(22)
"""

_JQ_WRAPPER = r"""#!__PYTHON__
import json, os, sys
from pathlib import Path

with (Path(os.environ["STUB_STATE"]) / "argv.jsonl").open("a") as log:
    log.write(json.dumps(["jq", *sys.argv[1:]]) + "\n")
os.execv("__JQ__", ["jq", *sys.argv[1:]])
"""


class _Fake:
    def __init__(self, tmp_path: Path) -> None:
        self.bin = tmp_path / "bin"
        self.state = tmp_path / "state"
        for directory in (self.bin, self.state):
            directory.mkdir()
        self.seed({})
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)
        real_jq = shutil.which("jq")
        assert real_jq, "the push script needs jq"
        (self.bin / "jq").write_text(
            _JQ_WRAPPER.replace("__PYTHON__", sys.executable).replace("__JQ__", real_jq)
        )
        (self.bin / "jq").chmod(0o755)

    def seed(self, roles: dict[str, list[dict[str, str]]]) -> None:
        (self.state / "roles.json").write_text(json.dumps(roles))

    def roles(self) -> dict[str, list[dict[str, str]]]:
        loaded: dict[str, list[dict[str, str]]] = json.loads(
            (self.state / "roles.json").read_text()
        )
        return loaded

    def run(
        self, resources: list[str] = RESOURCES, refuse_writes: bool = False
    ) -> subprocess.CompletedProcess[str]:
        for log in ("requests.jsonl", "argv.jsonl"):
            (self.state / log).unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "STUB_STATE": str(self.state),
            "STUB_EMAIL": ROOT_EMAIL,
            "STUB_PASSWORD": ROOT_PASSWORD,
            "STUB_RESOURCES": json.dumps(resources),
        }
        if refuse_writes:
            env["STUB_REFUSE"] = "1"
        return subprocess.run(
            [
                "bash",
                str(SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                ROLE,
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

    def argv(self) -> str:
        return (self.state / "argv.jsonl").read_text()


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def _all_allowed(resources: list[str]) -> list[dict[str, str]]:
    return [{"object": f"{k}:_all_default", "permission": "AllowAll"} for k in sorted(resources)]


def test_push_creates_the_role_and_grants_allowall_on_every_resource(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [post] = fake.requests("POST")
    assert post == {"method": "POST", "path": "/api/default/roles", "body": {"role": ROLE}}
    [put] = fake.requests("PUT")
    assert put["path"] == f"/api/default/roles/{ROLE}"
    assert put["body"] == {
        "add": _all_allowed(RESOURCES),
        "remove": [],
        "add_users": [],
        "remove_users": [],
    }
    assert sorted(fake.roles()[ROLE], key=lambda a: a["object"]) == _all_allowed(RESOURCES)


def test_push_on_an_existing_role_posts_nothing_and_grants_a_new_resource(fake: _Fake) -> None:
    fake.seed({ROLE: _all_allowed(RESOURCES[:2]), "other": []})
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("POST")
    assert sorted(fake.roles()[ROLE], key=lambda a: a["object"]) == _all_allowed(RESOURCES)
    assert fake.roles()["other"] == []


def test_push_runs_twice_and_holds_one_role(fake: _Fake) -> None:
    for _ in range(2):
        result = fake.run()
        assert result.returncode == 0, result.stderr
    assert sorted(fake.roles()) == [ROLE]


def test_push_fails_when_no_resource_type_is_listed(fake: _Fake) -> None:
    result = fake.run(resources=[])
    assert result.returncode != 0
    assert not fake.requests("PUT")


def test_push_fails_when_openobserve_refuses_the_write(fake: _Fake) -> None:
    assert fake.run(refuse_writes=True).returncode != 0


def test_push_keeps_the_root_password_off_command_lines_and_output(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert '["jq"' in fake.argv()
    assert ROOT_PASSWORD not in fake.argv()
    assert ROOT_PASSWORD not in result.stdout + result.stderr
