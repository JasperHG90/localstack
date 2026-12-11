"""Bifrost is OpenObserve's model provider, registered from git by a script.

Loop ticket `openobserve-model-provider`. OpenObserve's LLM judges, scorers and
evaluations call the org's default provider. The file in
openobserve/providers/ holds it without endpoint or key; the push script adds
the loopback endpoint and the Bifrost key from Vault. The API facts the fake
below copies come from spike:openobserve-model-provider/1 against OpenObserve
Enterprise at the production digest: GET lists `{"list": [...]}`, POST creates,
PUT /{id} updates in place, and the stored key is masked in every answer.

OpenObserve's SSRF guard refuses a provider on a private IP, so the provider
calls a socat sidecar on 127.0.0.1:18080 that forwards to Bifrost, with
ZO_SSRF_ALLOW_LOOPBACK on (same spike).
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
PROVIDERS = APPS / "openobserve" / "providers"
BIFROST = PROVIDERS / "bifrost.json"
JOBSPEC = APPS / "services" / "openobserve.hcl"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_providers.sh"
API = "/api/default/providers"
ENDPOINT = "http://127.0.0.1:18080/v1"
MODEL = "ollama/deepseek-v4.1-flash"

ROOT_EMAIL = "root@lab.orangecluster.nl"
ROOT_PASSWORD = "Root-Pass_w0rd-for-tests"
BIFROST_KEY = "sk-bf-test-key-0123456789"
FGA_KEY = '{{ with secret "${fga_key_secret}" }}{{ .Data.data.key }}{{ end }}'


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


def _bifrost() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(BIFROST.read_text())
    return loaded


# ---- the provider file ----


def test_file_defines_bifrost_as_the_default_openai_provider() -> None:
    assert _bifrost() == {
        "name": "Bifrost",
        "providerType": "openai",
        "defaultModel": MODEL,
        "availableModels": [MODEL],
        "isDefault": True,
    }


def test_file_folder_holds_only_the_bifrost_provider() -> None:
    assert sorted(p.name for p in PROVIDERS.iterdir()) == ["bifrost.json"]


def test_file_default_model_is_allowed_on_the_openobserve_virtual_key() -> None:
    key = _block(
        (APPS / "services.tf").read_text(), r'^resource "bifrost_virtual_key" "openobserve"'
    )
    provider, model = MODEL.split("/", 1)
    configs = re.findall(r"\{\s*provider\s*=\s*\"(\w+)\",\s*allowed_models\s*=\s*\[([^\]]*)\]", key)
    allowed = {(p, m.strip().strip('"')) for p, models in configs for m in models.split(",")}
    assert (provider, model) in allowed


# ---- the Terraform that runs the push ----


def _push_resource() -> str:
    services = (APPS / "services.tf").read_text()
    runs = [
        m.group(1)
        for m in re.finditer(r'^resource "terraform_data" "(\w+)"', services, re.M)
        if "openobserve_push_providers.sh"
        in _block(services, rf'^resource "terraform_data" "{m.group(1)}"')
    ]
    assert len(runs) == 1, f"terraform_data blocks running the push script: {runs}"
    return _block(services, rf'^resource "terraform_data" "{runs[0]}"')


def test_terraform_push_runs_on_every_apply_after_the_openobserve_job() -> None:
    resource = _push_resource()
    triggers = re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", resource, re.M)
    assert triggers == ["timestamp()"]
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", resource)
    assert depends
    assert "nomad_job.openobserve" in {d.strip() for d in depends.group(1).split(",")}


def test_terraform_provisioner_passes_folder_endpoint_and_key_path() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_providers.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "openobserve/providers" in provisioner
    assert f'"{ENDPOINT}"' in provisioner
    assert "vault_kv_secret_v2.openobserve_bifrost.name" in provisioner


def test_terraform_key_secret_carries_the_openobserve_virtual_key() -> None:
    secret = _block(
        (APPS / "secrets.tf").read_text(), r'^resource "vault_kv_secret_v2" "openobserve_bifrost"'
    )
    assert re.search(r'name\s*=\s*"default/openobserve/bifrost"', secret)
    assert re.search(r"api_key\s*=\s*bifrost_virtual_key\.openobserve\.value", secret)


# ---- the jobspec: loopback forwarder and SSRF setting ----


def _jobspec() -> str:
    return JOBSPEC.read_text()


def _task(name: str) -> str:
    return _block(_jobspec(), rf'^\s*task "{name}"')


def test_jobspec_allows_loopback_provider_endpoints() -> None:
    env = _block(_task("openobserve"), r"^\s*env\s*\{")
    assert re.search(r'^\s*ZO_SSRF_ALLOW_LOOPBACK\s*=\s*"true"\s*$', env, re.M)
    assert "ZO_SKIP_SSRF_CHECKS" not in _jobspec()


def test_jobspec_declares_the_forwarder_port() -> None:
    network = _block(_jobspec(), r"^\s*network\s*\{")
    port = _block(network, r'^\s*port "bifrost"')
    assert re.search(r"static\s*=\s*18080", port)


def test_jobspec_runs_a_pinned_socat_sidecar_on_loopback_to_bifrost() -> None:
    task = _task("bifrost-forwarder")
    lifecycle = _block(task, r"^\s*lifecycle\s*\{")
    assert re.search(r'hook\s*=\s*"prestart"', lifecycle)
    assert re.search(r"sidecar\s*=\s*true", lifecycle)
    config = _block(task, r"^\s*config\s*\{")
    assert re.search(r'image\s*=\s*"docker\.io/alpine/socat@sha256:[0-9a-f]{64}"', config)
    assert re.search(r'network_mode\s*=\s*"host"', config)
    assert "tcp-listen:18080,bind=127.0.0.1" in config
    assert "tcp-connect:${bifrost_address}" in config


def test_jobspec_bifrost_target_is_the_endpoint_this_root_polls() -> None:
    services = (APPS / "services.tf").read_text()
    ready = _block(services, r'^resource "null_resource" "bifrost_ready"')
    assert re.search(r'endpoint\s*=\s*"http://[\d.]+:\d+"', ready)
    job = _block(services, r'^resource "nomad_job" "openobserve"')
    assert re.search(
        r'bifrost_address\s*=\s*trimprefix\(null_resource\.bifrost_ready\.triggers\.endpoint, "http://"\)',
        job,
    )


# ---- the push script, against a fake OpenObserve ----

# Stand-ins for the commands the script runs. Each logs its argv, one JSON list
# per line, so a test can check that no secret reached a command line. The curl
# stand-in answers like OpenObserve at the production digest: 401 unless the
# root login came in on stdin, providers listed under "list", the key masked.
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
        "-field=api_key": os.environ["STUB_KEY"],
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
    if method != "GET" and os.environ.get("STUB_REFUSE"):
        sys.exit(22)
    body = None
    if "--data" in args:
        data = args[args.index("--data") + 1]
        body = json.loads(Path(data[1:]).read_text() if data.startswith("@") else data)
    with (state / "requests.jsonl").open("a") as log:
        log.write(json.dumps({"method": method, "path": path, "body": body}) + "\n")
    stored = json.loads((state / "providers.json").read_text())

    def masked(p):
        return {k: v for k, v in p.items() if k != "authConfig"} | {"authConfigMasked": True}

    def answer(reply):
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.exit(0)

    if path == "/api/default/providers":
        if method == "GET":
            answer({"list": [masked(p) for p in stored]})
        if method == "POST":
            if any(p["name"] == body["name"] for p in stored):
                sys.exit(22)
            new = {**body, "id": f"id-{len(stored)}"}
            (state / "providers.json").write_text(json.dumps([*stored, new]))
            answer(masked(new))
    if path.startswith("/api/default/providers/") and method == "PUT":
        ident = path.rsplit("/", 1)[1]
        if not any(p["id"] == ident for p in stored):
            sys.exit(22)
        new = {**body, "id": ident}
        (state / "providers.json").write_text(
            json.dumps([new if p["id"] == ident else p for p in stored])
        )
        answer(masked(new))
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
        self.seed([])
        stub = _STUB.replace("__PYTHON__", sys.executable)
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(stub)
            (self.bin / command).chmod(0o755)
        # The real jq builds the body, so a wrapper logs its argv and runs it.
        real_jq = shutil.which("jq")
        assert real_jq, "the push script needs jq"
        (self.bin / "jq").write_text(
            _JQ_WRAPPER.replace("__PYTHON__", sys.executable).replace("__JQ__", real_jq)
        )
        (self.bin / "jq").chmod(0o755)

    def seed(self, stored: list[dict[str, Any]]) -> None:
        (self.state / "providers.json").write_text(json.dumps(stored))

    def stored(self) -> list[dict[str, Any]]:
        loaded: list[dict[str, Any]] = json.loads((self.state / "providers.json").read_text())
        return loaded

    def run(self, refuse_writes: bool = False) -> subprocess.CompletedProcess[str]:
        for log in ("requests.jsonl", "argv.jsonl"):
            (self.state / log).unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "STUB_STATE": str(self.state),
            "STUB_EMAIL": ROOT_EMAIL,
            "STUB_PASSWORD": ROOT_PASSWORD,
            "STUB_KEY": BIFROST_KEY,
        }
        if refuse_writes:
            env["STUB_REFUSE"] = "1"
        return subprocess.run(
            [
                "bash",
                str(PUSH_SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                str(PROVIDERS),
                ENDPOINT,
                "default/openobserve/bifrost",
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


def _want() -> dict[str, Any]:
    return {**_bifrost(), "endpoint": ENDPOINT, "authConfig": {"api_key": BIFROST_KEY}}


def test_push_creates_the_provider_with_endpoint_and_key_on_a_fresh_org(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [post] = fake.requests("POST")
    assert post["path"] == API
    assert post["body"] == _want()
    assert not fake.requests("PUT")


def test_push_updates_an_existing_provider_by_id_without_a_second_post(fake: _Fake) -> None:
    other = {"id": "id-other", "name": "Other", "providerType": "anthropic", "isDefault": False}
    stale = {"id": "id-bifrost", "name": "Bifrost", "providerType": "openai", "isDefault": False}
    fake.seed([other, stale])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("POST")
    [put] = fake.requests("PUT")
    assert put["path"] == f"{API}/id-bifrost"
    assert put["body"] == _want()
    assert [p for p in fake.stored() if p["name"] == "Other"] == [other]


def test_push_runs_twice_and_still_holds_one_provider(fake: _Fake) -> None:
    for _ in range(2):
        result = fake.run()
        assert result.returncode == 0, result.stderr
    assert [p["name"] for p in fake.stored()] == ["Bifrost"]


def test_push_keeps_the_key_and_password_off_command_lines_and_output(fake: _Fake) -> None:
    fake.seed([{"id": "id-bifrost", "name": "Bifrost"}])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert '["jq"' in fake.argv(), "the jq wrapper logged nothing"
    for secret in (BIFROST_KEY, ROOT_PASSWORD):
        assert secret not in fake.argv()
        assert secret not in result.stdout
        assert secret not in result.stderr


def test_push_fails_when_openobserve_refuses_the_write(fake: _Fake) -> None:
    result = fake.run(refuse_writes=True)
    assert result.returncode != 0


# ---- OpenFGA's preshared key, which loopback reach makes necessary ----


def test_openfga_server_requires_the_preshared_key_from_vault() -> None:
    openfga = (APPS / "services" / "openfga.hcl").read_text()
    server = _block(openfga, r'^\s*task "openfga"')
    env = _block(server, r"^\s*env\s*\{")
    assert re.search(r'^\s*OPENFGA_AUTHN_METHOD\s*=\s*"preshared"\s*$', env, re.M)
    assert f"OPENFGA_AUTHN_PRESHARED_KEYS={FGA_KEY}" in server


def test_openfga_openobserve_sends_the_key_from_vault() -> None:
    task = _task("openobserve")
    env = _block(task, r"^\s*env\s*\{")
    assert re.search(r'^\s*O2_OPENFGA_AUTH_METHOD\s*=\s*"api_token"\s*$', env, re.M)
    assert f'O2_OPENFGA_API_TOKEN="{FGA_KEY}"' in task


def test_openfga_both_vault_copies_come_from_one_random_password() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    assert re.search(r'^resource "random_password" "openfga_preshared_key"', secrets, re.M)
    for name, path in (
        ("openfga_preshared_key", "default/openfga/preshared"),
        ("openobserve_openfga_key", "default/openobserve/openfga"),
    ):
        secret = _block(secrets, rf'^resource "vault_kv_secret_v2" "{name}"')
        assert re.search(rf'name\s*=\s*"{path}"', secret)
        assert re.search(r"key\s*=\s*random_password\.openfga_preshared_key\.result", secret)


def test_openfga_jobs_get_the_key_paths_not_the_key() -> None:
    services = (APPS / "services.tf").read_text()
    fga = _block(services, r'^resource "nomad_job" "openfga"')
    oo = _block(services, r'^resource "nomad_job" "openobserve"')
    assert re.search(r"fga_key_secret\s*=\s*vault_kv_secret_v2\.openfga_preshared_key\.path", fga)
    assert re.search(r"fga_key_secret\s*=\s*vault_kv_secret_v2\.openobserve_openfga_key\.path", oo)
    assert "random_password.openfga_preshared_key" not in fga + oo
