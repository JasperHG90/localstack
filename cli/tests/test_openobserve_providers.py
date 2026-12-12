"""Bifrost is OpenObserve's model provider, registered from git by a script.

Loop ticket `openobserve-model-provider`. OpenObserve's LLM judges, scorers and
evaluations call the org's default provider. The file in
openobserve/providers/ holds it without endpoint or key; the push script adds
the loopback endpoint and the Bifrost key from Vault. The API facts the fake
below copies come from spike:openobserve-model-provider/1 against OpenObserve
Enterprise at the production digest: GET lists `{"list": [...]}`, POST creates,
PUT /{id} updates in place, and the stored key is masked in every answer.

Loop ticket `openobserve-ollama-models`. The file carries no model list: the
script fills `availableModels` from Bifrost's `GET /v1/models` on the
openobserve key, keeping the `ollama/` ids, because OpenObserve refuses a
scorer on a model outside that list (spike:openobserve-ollama-models/2) and
the catalog answers on the key whatever models it allows
(spike:openobserve-ollama-models/1).

OpenObserve's SSRF guard refuses a provider on a private IP, so the provider
calls a socat sidecar on 127.0.0.1:18080 that forwards to Bifrost, with
ZO_SSRF_ALLOW_LOOPBACK on (same spike).

"Bifrost decisions" is a second provider, of type systemone, for scorers on the
decision model clef:27b, which chat completions refuse. Each file names its
path on the forwarder; this one also names its models, which the script checks
against the catalog instead of filling them in. OpenObserve v1.2.0 accepted the
type and stores the endpoint as .../typesafe/v1/systemone (checked live on
2026-12-12).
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
DECISIONS = PROVIDERS / "bifrost_decisions.json"
JOBSPEC = APPS / "services" / "openobserve.hcl"
PUSH_SCRIPT = REPO_ROOT / "scripts" / "openobserve_push_providers.sh"
API = "/api/default/providers"
FORWARDER = "http://127.0.0.1:18080"
ENDPOINT = f"{FORWARDER}/v1"
DECISIONS_ENDPOINT = f"{FORWARDER}/typesafe/v1"
DECISION_MODEL = "ollama/clef:27b"
BIFROST_URL = "http://192.168.2.50:8080"
CATALOG = [
    "ollama/glm-5.3",
    "gemini/gemini-3-pro",
    "ollama/deepseek-v4.1-flash",
    "ollama/clef:27b",
]
# The chat provider gets the catalog less clef, which the decisions file names.
OLLAMA_MODELS = ["ollama/deepseek-v4.1-flash", "ollama/glm-5.3"]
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


def _decisions() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(DECISIONS.read_text())
    return loaded


# ---- the provider file ----


def test_file_defines_bifrost_as_the_default_openai_provider() -> None:
    assert _bifrost() == {
        "name": "Bifrost",
        "providerType": "openai",
        "path": "/v1",
        "defaultModel": MODEL,
        "isDefault": True,
    }


def test_file_defines_the_clef_decision_provider_on_the_systemone_route() -> None:
    assert _decisions() == {
        "name": "Bifrost decisions",
        "providerType": "systemone",
        "path": "/typesafe/v1",
        "defaultModel": DECISION_MODEL,
        "availableModels": [DECISION_MODEL],
        "isDefault": False,
    }


def test_file_folder_holds_the_two_bifrost_providers() -> None:
    assert sorted(p.name for p in PROVIDERS.iterdir()) == ["bifrost.json", "bifrost_decisions.json"]


def test_file_default_model_is_allowed_on_the_openobserve_virtual_key() -> None:
    key = _block(
        (APPS / "services.tf").read_text(), r'^resource "bifrost_virtual_key" "openobserve"'
    )
    provider, model = MODEL.split("/", 1)
    configs = re.findall(r"\{\s*provider\s*=\s*\"(\w+)\",\s*allowed_models\s*=\s*\[([^\]]*)\]", key)
    allowed = {(p, m.strip().strip('"')) for p, models in configs for m in models.split(",")}
    assert (provider, model) in allowed or (provider, "*") in allowed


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


def test_terraform_provisioner_passes_folder_endpoints_and_key_path() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_push_providers.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "openobserve/providers" in provisioner
    assert f'"{FORWARDER}"' in provisioner
    assert "vault_kv_secret_v2.openobserve_bifrost.name" in provisioner
    assert "null_resource.bifrost_ready.triggers.endpoint" in provisioner
    assert not re.search(r"192\.168\.2\.50", provisioner)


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
    if path == "/v1/models":
        bearer = f'header = "Authorization: Bearer {os.environ["STUB_KEY"]}"'
        with (state / "requests.jsonl").open("a") as log:
            log.write(json.dumps({"method": "GET", "path": path, "url": url,
                                  "key_on_stdin": bearer in config}) + "\n")
        if bearer not in config or os.environ.get("STUB_CATALOG_FAIL"):
            sys.exit(22)
        catalog = json.loads((state / "catalog.json").read_text())
        models = [{"id": i, "owned_by": i.split("/")[0]} for i in catalog]
        sys.stdout.write(json.dumps({"data": models}))
        sys.exit(0)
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
        self.catalog(CATALOG)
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

    def catalog(self, ids: list[str]) -> None:
        (self.state / "catalog.json").write_text(json.dumps(ids))

    def stored(self) -> list[dict[str, Any]]:
        loaded: list[dict[str, Any]] = json.loads((self.state / "providers.json").read_text())
        return loaded

    def run(
        self,
        refuse_writes: bool = False,
        catalog_fails: bool = False,
        providers: Path = PROVIDERS,
    ) -> subprocess.CompletedProcess[str]:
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
        if catalog_fails:
            env["STUB_CATALOG_FAIL"] = "1"
        return subprocess.run(
            [
                "bash",
                str(PUSH_SCRIPT),
                "orangepi@192.168.2.29",
                "/nonexistent/id_rsa",
                "secret",
                "default/openobserve/root",
                str(providers),
                FORWARDER,
                "default/openobserve/bifrost",
                BIFROST_URL,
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


def _want() -> dict[str, dict[str, Any]]:
    bifrost = {k: v for k, v in _bifrost().items() if k != "path"}
    decisions = {k: v for k, v in _decisions().items() if k != "path"}
    return {
        "Bifrost": {
            **bifrost,
            "availableModels": OLLAMA_MODELS,
            "endpoint": ENDPOINT,
            "authConfig": {"api_key": BIFROST_KEY},
        },
        "Bifrost decisions": {
            **decisions,
            "endpoint": DECISIONS_ENDPOINT,
            "authConfig": {"api_key": BIFROST_KEY},
        },
    }


def _bodies(requests: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {r["body"]["name"]: r["body"] for r in requests}


def test_push_creates_both_providers_with_endpoint_and_key_on_a_fresh_org(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    posts = fake.requests("POST")
    assert {p["path"] for p in posts} == {API}
    assert _bodies(posts) == _want()
    assert not fake.requests("PUT")


def test_push_updates_existing_providers_by_id_without_a_second_post(fake: _Fake) -> None:
    other = {"id": "id-other", "name": "Other", "providerType": "anthropic", "isDefault": False}
    stale = {"id": "id-bifrost", "name": "Bifrost", "providerType": "openai", "isDefault": False}
    decisions = {"id": "id-dec", "name": "Bifrost decisions", "providerType": "systemone"}
    fake.seed([other, stale, decisions])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert not fake.requests("POST")
    puts = fake.requests("PUT")
    assert sorted(p["path"] for p in puts) == [f"{API}/id-bifrost", f"{API}/id-dec"]
    assert _bodies(puts) == _want()
    assert [p for p in fake.stored() if p["name"] == "Other"] == [other]


def test_push_runs_twice_and_still_holds_one_of_each_provider(fake: _Fake) -> None:
    for _ in range(2):
        result = fake.run()
        assert result.returncode == 0, result.stderr
    assert sorted(p["name"] for p in fake.stored()) == ["Bifrost", "Bifrost decisions"]


def test_push_keeps_the_key_and_password_off_command_lines_and_output(fake: _Fake) -> None:
    fake.seed([{"id": "id-bifrost", "name": "Bifrost"}])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert '["jq"' in fake.argv(), "the jq wrapper logged nothing"
    for secret in (BIFROST_KEY, ROOT_PASSWORD):
        assert secret not in fake.argv()
        assert secret not in result.stdout
        assert secret not in result.stderr


def test_push_fills_available_models_from_the_catalog_only_where_the_file_names_none(
    fake: _Fake,
) -> None:
    fake.catalog(
        ["ollama/zeta", "embark/embedding", MODEL, DECISION_MODEL, "ollama/alpha:7b", "gemini/x"]
    )
    result = fake.run()
    assert result.returncode == 0, result.stderr
    bodies = _bodies(fake.requests("POST"))
    assert bodies["Bifrost"]["availableModels"] == ["ollama/alpha:7b", MODEL, "ollama/zeta"]
    assert bodies["Bifrost decisions"]["availableModels"] == [DECISION_MODEL]
    [catalog] = [r for r in fake.requests("GET") if r["path"] == "/v1/models"]
    assert catalog["url"] == f"{BIFROST_URL}/v1/models"


def test_push_sends_the_key_to_bifrost_on_stdin(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr
    [catalog] = [r for r in fake.requests("GET") if r["path"] == "/v1/models"]
    assert catalog["key_on_stdin"]


@pytest.mark.parametrize(
    "catalog",
    [[], ["gemini/x", "embark/embedding"], ["ollama/glm-5.3"]],
    ids=["empty", "no-ollama", "no-default"],
)
def test_push_fails_when_the_catalog_lacks_models(fake: _Fake, catalog: list[str]) -> None:
    fake.catalog(catalog)
    result = fake.run()
    assert result.returncode != 0
    assert not fake.requests("POST")
    assert not fake.requests("PUT")


@pytest.mark.parametrize(
    ("catalog", "missing"),
    [([DECISION_MODEL], MODEL), ([MODEL], DECISION_MODEL)],
    ids=["chat-default", "decision-model"],
)
def test_push_fails_when_the_catalog_lacks_a_named_model_and_names_it(
    fake: _Fake, catalog: list[str], missing: str
) -> None:
    fake.catalog(catalog)
    result = fake.run()
    assert result.returncode != 0
    assert missing in result.stderr
    assert not fake.requests("POST")
    assert not fake.requests("PUT")


@pytest.mark.parametrize(
    "broken",
    [
        {"name": "X", "providerType": "openai", "defaultModel": MODEL},
        {"name": "X", "providerType": "openai", "path": "/v1"},
        {
            "name": "X",
            "providerType": "openai",
            "path": "/v1",
            "defaultModel": MODEL,
            "availableModels": [],
        },
    ],
    ids=["no-path", "no-default-model", "empty-model-list"],
)
def test_push_refuses_a_malformed_file_before_any_write(
    fake: _Fake, tmp_path: Path, broken: dict[str, Any]
) -> None:
    folder = tmp_path / "providers"
    folder.mkdir()
    shutil.copy(BIFROST, folder / BIFROST.name)
    (folder / "x.json").write_text(json.dumps(broken))
    result = fake.run(providers=folder)
    assert result.returncode != 0
    assert "x.json" in result.stderr
    assert not fake.requests("POST")
    assert not fake.requests("PUT")


def test_push_fails_when_the_catalog_call_fails(fake: _Fake) -> None:
    result = fake.run(catalog_fails=True)
    assert result.returncode != 0
    assert not fake.requests("POST")
    assert not fake.requests("PUT")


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
