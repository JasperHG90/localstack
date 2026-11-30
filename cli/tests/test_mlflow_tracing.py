"""Drift tests: MLflow runs behind Vault OIDC and keeps nothing on its node.

The MLflow job removed in fab7e538 answered every request with no credential
(ROADMAP N4). Each test here pins one way the new job could quietly go back to
that, or lose its users and tokens on a restart: eval row r1 of loop ticket
`mlflow-tracing` lists them.

The jobspec is read as Terraform renders it: every `templatefile` argument of
`nomad_job.mlflow` that is a string literal, or a `local` holding one, is
substituted. Resource references stay as `${name}` placeholders.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
INFRA = REPO_ROOT / "deployments" / "infrastructure"
JOBSPEC = APPS / "services" / "mlflow.hcl"
IMAGE_DIR = APPS / "services" / "mlflow"
APP_SERVICES = APPS / "services.tf"
DATABASE = APPS / "database.tf"
STORAGE = APPS / "storage.tf"
BACKUP = INFRA / "services" / "backup-s3.hcl"
HAPROXY = INFRA / "services" / "haproxy.hcl"

LAB_ISSUER = "https://vault.lab.orangecluster.nl/v1/identity/oidc/provider/lab"
WORKLOAD_ISSUER = "https://vault.lab.orangecluster.nl/v1/identity/oidc"
EDGE_HOST = "mlflow.lab.orangecluster.nl"
NODE = "orangepi4a"
NODE_ADDRESS = "192.168.2.29"
CREDENTIAL_VARS = [
    "SECRET_KEY",
    "OIDC_CLIENT_SECRET_VAULT",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
]
GO_TEMPLATE = re.compile(r"^\{\{[^}]*\}\}$")


def _block(text: str, header: str) -> str:
    """The body of the first block whose opening line matches `header`, by brace depth."""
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


def _rendered() -> str:
    services = APP_SERVICES.read_text()
    job = _block(services, r'^resource "nomad_job" "mlflow"')
    text = JOBSPEC.read_text()
    for name, value in re.findall(r"^\s*(\w+)\s*=\s*(\S.*?)\s*$", job, re.M):
        literal = re.fullmatch(r'"([^"$]*)"', value)
        local = re.fullmatch(r"local\.(\w+)", value)
        if local:
            found = re.search(rf'^\s*{local.group(1)}\s*=\s*"([^"]*)"', services, re.M)
            literal = found
        if literal:
            text = text.replace("${" + name + "}", literal.group(1))
    return text.replace("$${", "${")


@pytest.fixture(scope="module")
def jobspec() -> str:
    if not JOBSPEC.exists():
        pytest.fail(f"{JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    return _rendered()


def _templates(jobspec: str) -> dict[str, str]:
    """Each `template` block's heredoc data, keyed by its destination."""
    found = {}
    for match in re.finditer(r"^\s*template\s*\{", jobspec, re.M):
        body = _block(jobspec[match.start() :], r"template\s*\{")
        data = re.search(r"<<-?(\w+)\n(.*?)\n\s*\1\s*$", body, re.S | re.M)
        destination = re.search(r'destination\s*=\s*"([^"]+)"', body)
        if data and destination:
            found[destination.group(1)] = data.group(2)
    if not found:
        pytest.fail("mlflow.hcl has no template block with data and a destination")
    return found


def _env_block(jobspec: str) -> dict[str, str]:
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', _block(jobspec, r"^\s*env\s*\{"), re.M))


def _assignments(jobspec: str) -> dict[str, list[str]]:
    """Every `NAME=value` line in a template, with the destination it renders to."""
    found: dict[str, list[str]] = {}
    for destination, data in _templates(jobspec).items():
        for name, value in re.findall(r"^\s*([A-Z][A-Z0-9_]*)=(.*)$", data, re.M):
            found.setdefault(name, []).append(value.strip())
            found.setdefault(f"{name}@", []).append(destination)
    return found


def _command(jobspec: str) -> str:
    """The task's command and args joined into one command line."""
    config = _block(jobspec, r"^\s*config\s*\{")
    command = re.search(r'^\s*command\s*=\s*"([^"]+)"', config, re.M)
    args = re.search(r"args\s*=\s*\[(.*?)\n\s*\]", config, re.S)
    if not command or not args:
        pytest.fail("mlflow.hcl has no command and args list in its config block")
    return " ".join([command.group(1), *re.findall(r'"([^"]*)"', args.group(1))])


def _providers(jobspec: str) -> dict[str, dict[str, Any]]:
    files = [data for dest, data in _templates(jobspec).items() if dest.endswith(".json")]
    if len(files) != 1:
        pytest.fail(f"expected one rendered AUTH_PROVIDERS JSON file, found {len(files)}")
    actions = re.sub(r"\{\{-?\s*(?:with|end)\b.*?\}\}", "", files[0])
    providers = json.loads(re.sub(r"\{\{.*?\}\}", "x", actions))
    return {p["id"]: p for p in providers}


def test_runs_mlflow_3_with_the_oidc_auth_app(jobspec: str) -> None:
    image = re.search(r'image\s*=\s*"ghcr\.io/jasperhg90/mlflow:v(3\.\d+\.\d+)-\d+"', jobspec)
    assert image, (
        "mlflow.hcl does not run an exact build of our MLflow 3 image"
        " (ghcr.io/jasperhg90/mlflow:v3.x.y-N)"
    )
    base = re.search(
        r'mlflow_base_image\s*=\s*"ghcr\.io/mlflow/mlflow:v(3\.\d+\.\d+)"', APP_SERVICES.read_text()
    )
    assert base and base.group(1) == image.group(1), (
        "the image tag and mlflow_base_image name different MLflow versions"
    )
    command = _command(jobspec)
    assert re.match(r"mlflow server .*--app-name oidc-auth\b", command), (
        "MLflow starts without --app-name oidc-auth, so it answers every request unauthenticated"
    )


def test_image_installs_a_hash_locked_plugin() -> None:
    wanted = (IMAGE_DIR / "requirements.in").read_text()
    assert re.search(r"^mlflow-oidc-auth==\d+\.\d+\.\d+$", wanted, re.M), (
        "mlflow-oidc-auth is not pinned"
    )
    assert "--require-hashes -r" in (IMAGE_DIR / "Dockerfile.mlflow").read_text(), (
        "the image installs without --require-hashes, so a rebuild can pull an unreviewed set"
    )
    locked = (IMAGE_DIR / "requirements.txt").read_text()
    for name in ("mlflow-oidc-auth", "psycopg2-binary", "boto3"):
        entry = re.search(rf"^{name}==\S+ \\\n\s+--hash=sha256:", locked, re.M)
        assert entry, f"requirements.txt has no hash-pinned {name}"


def test_runs_on_orangepi4a(jobspec: str) -> None:
    constraint = _block(jobspec, r"^\s*constraint\s*\{")
    assert '"${attr.unique.hostname}"' in constraint
    assert re.search(rf'value\s*=\s*"{NODE}"', constraint), f"MLflow is not pinned to {NODE}"


def test_has_the_browser_and_the_workload_provider(jobspec: str) -> None:
    env = _env_block(jobspec)
    assert env.get("AUTH_PROVIDERS_FILE", "").startswith("/local/"), (
        "AUTH_PROVIDERS_FILE is not set"
    )
    providers = _providers(jobspec)
    assert set(providers) == {"vault", "vault-workload"}, f"providers are {sorted(providers)}"
    browser, workload = providers["vault"], providers["vault-workload"]
    assert browser["issuer"] == LAB_ISSUER
    assert browser["discovery_url"].startswith(LAB_ISSUER + "/")
    assert browser.get("interactive", True) is True
    assert workload["issuer"] == WORKLOAD_ISSUER
    assert workload["discovery_url"].startswith(WORKLOAD_ISSUER + "/")
    assert workload["interactive"] is False
    assert workload["audience"] == "mlflow"


def test_asks_only_for_scopes_vault_advertises(jobspec: str) -> None:
    scope = _env_block(jobspec).get("OIDC_SCOPE", "")
    assert scope.split() == ["openid", "email", "groups"], (
        f"OIDC_SCOPE is {scope!r}; Vault's lab provider advertises no profile scope"
    )


def test_backend_store_is_postgres_from_vault(jobspec: str) -> None:
    uri = _assignments(jobspec).get("MLFLOW_BACKEND_STORE_URI", [])
    assert (
        len(uri) == 1
        and uri[0].startswith("postgresql+psycopg2://{{")
        and uri[0].endswith("/mlflow")
    ), f"MLFLOW_BACKEND_STORE_URI is {uri}, not the mlflow Postgres database templated from Vault"


def test_plugin_store_is_postgres_from_vault(jobspec: str) -> None:
    uri = _assignments(jobspec).get("OIDC_USERS_DB_URI", [])
    assert (
        len(uri) == 1
        and uri[0].startswith("postgresql+psycopg2://{{")
        and uri[0].endswith("/mlflow_auth")
    ), f"OIDC_USERS_DB_URI is {uri}: unset or SQLite loses every user and token on restart"
    assert "sqlite" not in jobspec.lower()


def test_secret_key_comes_from_vault(jobspec: str) -> None:
    key = _assignments(jobspec).get("SECRET_KEY", [])
    assert len(key) == 1 and GO_TEMPLATE.match(key[0]), (
        f"SECRET_KEY is {key}: unset means a random key and every session dies on restart"
    )


@pytest.mark.parametrize("name", CREDENTIAL_VARS)
def test_credential_is_templated_into_secrets(jobspec: str, name: str) -> None:
    found = _assignments(jobspec)
    values, destinations = found.get(name, []), found.get(f"{name}@", [])
    assert values, f"{name} is never set"
    assert all(GO_TEMPLATE.match(v) for v in values), f"{name} carries a literal value"
    assert all(d.startswith("secrets/") for d in destinations), f"{name} renders outside secrets/"
    assert name not in _env_block(jobspec), f"{name} is in the env block Nomad stores and prints"


def test_database_uris_name_the_psycopg2_driver(jobspec: str) -> None:
    # SQLAlchemy 2.1 maps a bare postgresql:// to psycopg 3, which the image
    # does not ship; MLflow then fails at start with "No module named 'psycopg'".
    assert not re.search(r"postgresql://", jobspec), (
        "a Postgres URI leaves the driver to SQLAlchemy"
    )


def test_database_uris_carry_no_literal_password(jobspec: str) -> None:
    userinfo = re.findall(r"postgresql\+psycopg2://([^@\n]*)@", jobspec)
    assert userinfo, "no Postgres URI found"
    for part in userinfo:
        assert re.fullmatch(r"\{\{[^}]*\}\}:\{\{[^}]*\}\}", part), (
            f"Postgres URI user:password is {part!r}, not templated from Vault"
        )


def test_checks_only_health(jobspec: str) -> None:
    paths = [
        re.search(r'path\s*=\s*"([^"]*)"', _block(jobspec[m.start() :], r"check\s*\{"))
        for m in re.finditer(r"^\s*check\s*\{", jobspec, re.M)
    ]
    assert paths, "the mlflow service has no check"
    assert all(p and p.group(1) == "/health" for p in paths), (
        "a check probes a path other than /health, which needs a credential and fails"
    )


def test_artifacts_go_to_the_mlflow_bucket(jobspec: str) -> None:
    command = _command(jobspec)
    assert "--artifacts-destination s3://mlflow/" in command
    assert "--serve-artifacts" in command


def test_both_databases_are_owned_by_the_mlflow_role() -> None:
    database = DATABASE.read_text()
    roles = re.search(r"^\s*roles\s*=\s*\[(.*?)\]", database, re.S | re.M)
    assert roles and "mlflow" in re.findall(r'"([^"]+)"', roles.group(1)), (
        "database.tf declares no mlflow role"
    )
    databases = _block(database, r"^\s*databases\s*=\s*\{")
    for name in ("mlflow", "mlflow_auth"):
        body = _block(databases, rf"^\s*{name}\s*=\s*\{{")
        assert re.search(r'owner\s*=\s*"mlflow"', body), f"database {name} is not owned by mlflow"


def test_storage_declares_the_mlflow_bucket() -> None:
    buckets = _block(STORAGE.read_text(), r"^\s*buckets\s*=\s*\{")
    assert re.search(r'^\s*"?mlflow"?\s*=\s*\{', buckets, re.M), (
        "local.buckets has no mlflow bucket"
    )


def test_backup_copies_the_mlflow_bucket() -> None:
    assert re.search(
        r"^\s*rclone sync seaweedfs:mlflow gcs:\$\{gcs_bucket\}/minio/mlflow/ .*\|\| rc=1$",
        BACKUP.read_text(),
        re.M,
    ), "backup-s3.hcl does not sync the mlflow bucket to GCS"


def test_haproxy_routes_the_edge_host_to_the_job(jobspec: str) -> None:
    haproxy = HAPROXY.read_text()
    acl = re.search(
        rf"^\s*acl\s+(\S+)\s+hdr\(host\)\s+-i\s+{re.escape(EDGE_HOST)}\s*$", haproxy, re.M
    )
    assert acl, f"HAProxy has no host rule for {EDGE_HOST}"
    backend = re.search(rf"^\s*use_backend\s+(\S+)\s+if\s+{acl.group(1)}\s*$", haproxy, re.M)
    assert backend, f"HAProxy matches {EDGE_HOST} but sends it to no backend"
    port = re.search(r'port\s+"http"\s*\{\s*static\s*=\s*(\d+)', jobspec)
    assert port, "mlflow.hcl maps no static http port"
    server = re.search(
        rf"^backend {backend.group(1)}\n(?:\s+.*\n)*?\s+server \S+ (\S+)", haproxy, re.M
    )
    assert server and server.group(1) == f"{NODE_ADDRESS}:{port.group(1)}", (
        f"backend {backend.group(1)} does not point at {NODE_ADDRESS}:{port.group(1)}"
    )


BIFROST_JOBSPEC = APPS / "services" / "bifrost.hcl"
APP_SECRETS = APPS / "secrets.tf"


def test_mlflow_bifrost_key_allows_only_ollama() -> None:
    key = _block(APP_SERVICES.read_text(), r'^resource "bifrost_virtual_key" "mlflow"')
    providers = re.findall(r'provider\s*=\s*"([^"]+)"', key)
    assert providers == ["ollama"], f"the mlflow key reaches {providers}, not Ollama alone"


def test_mlflow_bifrost_key_is_written_to_vault() -> None:
    kv = _block(APP_SECRETS.read_text(), r'^resource "vault_kv_secret_v2" "mlflow_bifrost"')
    assert re.search(r'name\s*=\s*"default/mlflow/[^"]+"', kv), (
        "the key is not under default/mlflow/"
    )
    assert "bifrost_virtual_key.mlflow.value" in kv


def test_mlflow_calls_bifrost_with_its_key_from_vault(jobspec: str) -> None:
    assert "OPENAI_API_KEY" not in _env_block(jobspec), "the key is in the env block Nomad prints"
    key = _assignments(jobspec).get("OPENAI_API_KEY", [])
    assert len(key) == 1 and GO_TEMPLATE.match(key[0]), f"OPENAI_API_KEY is {key}, not from Vault"
    assert _env_block(jobspec).get("OPENAI_BASE_URL") == "http://192.168.2.50:8080/v1"


def test_bifrost_routes_mlflow_gpt_5_mini_to_deepseek() -> None:
    rules = [
        r
        for r in re.findall(
            r"\{\s*\"id\":.*?\"targets\":\s*\[.*?\]\s*\}", BIFROST_JOBSPEC.read_text(), re.S
        )
        if '"mlflow-detect-issues"' in r
    ]
    assert len(rules) == 1, "bifrost.hcl has no mlflow-detect-issues routing rule"
    rule = json.loads(rules[0])
    assert rule["cel_expression"] == 'virtual_key_name == "mlflow" && model == "gpt-5-mini"'
    assert rule["targets"] == [{"provider": "ollama", "model": "deepseek-v4.1-flash", "weight": 1}]
    # Hand-made rules in Bifrost's live store hold priorities 0-3, and a config
    # rule reusing one stops Bifrost at boot; the passthrough at 10 would catch
    # the mlflow key first.
    assert 4 <= rule["priority"] <= 9
