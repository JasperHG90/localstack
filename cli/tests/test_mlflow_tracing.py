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
IMAGE_DIR = REPO_ROOT / "applications" / "mlflow"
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
    "_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN",
    "MLFLOW_TRACKING_PASSWORD",
    "MLFLOW_CRYPTO_KEK_PASSPHRASE",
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
        for name, value in re.findall(r"^\s*([A-Z_][A-Z0-9_]*)=(.*)$", data, re.M):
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


def test_bifrost_no_longer_aliases_gpt_5_mini_for_mlflow() -> None:
    # The `bifrost` gateway endpoint replaced the alias the Detect Issues
    # dialog needed (loop ticket mlflow-gateway-endpoint).
    bifrost = BIFROST_JOBSPEC.read_text()
    assert "mlflow-detect-issues" not in bifrost
    assert "gpt-5-mini" not in bifrost


# Loop ticket `mlflow-gateway-endpoint`, eval row r1: MLflow's own judge and
# Detect Issues jobs reach the `bifrost` gateway endpoint that Terraform makes.

PATCH = IMAGE_DIR / "oidc-internal-gateway-token.patch"
INFRA_OIDC = INFRA / "oidc.tf"
INFRA_IDENTITY = INFRA / "identity.tf"
GATEWAY_SECRETS = [
    "_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN",
    "MLFLOW_TRACKING_PASSWORD",
    "MLFLOW_CRYPTO_KEK_PASSPHRASE",
]


def _dockerfile_runs() -> list[str]:
    """Each RUN instruction in Dockerfile.mlflow, continuation lines joined."""
    text = (IMAGE_DIR / "Dockerfile.mlflow").read_text().replace("\\\n", " ")
    return [line for line in text.splitlines() if line.startswith("RUN ")]


def test_image_applies_the_gateway_token_patch_after_a_dry_run() -> None:
    patch = PATCH.read_text()
    assert "+++ b/mlflow_oidc_auth/middleware/auth_middleware.py" in patch
    assert "hmac.compare_digest" in patch and '"/gateway/"' in patch
    assert re.search(
        r"^COPY oidc-internal-gateway-token\.patch ",
        (IMAGE_DIR / "Dockerfile.mlflow").read_text(),
        re.M,
    ), "Dockerfile.mlflow does not copy the patch in"
    runs = [r for r in _dockerfile_runs() if "patch -p1" in r]
    assert len(runs) == 1, "the patch is not applied in exactly one RUN"
    steps = [step.strip() for step in runs[0].removeprefix("RUN ").split("&&")]
    assert not any(";" in step or "||" in step for step in steps), (
        "a step is joined by something other than &&, so its failure does not stop the build"
    )
    dry = [i for i, step in enumerate(steps) if step.startswith("patch -p1 --dry-run")]
    real = [i for i, step in enumerate(steps) if re.match(r"patch -p1 (?!--dry-run)", step)]
    install = [i for i, step in enumerate(steps) if re.search(r"apt-get install .*\bpatch$", step)]
    assert install and dry and real and install[0] < dry[0] < real[0], steps
    assert "cd /usr/local/lib/python3.11/site-packages" in steps[: dry[0]]


def test_image_tag_carries_the_patch() -> None:
    assert re.search(
        r'^\s*mlflow_image\s*=\s*"ghcr\.io/jasperhg90/mlflow:v3\.18\.0-2"',
        APP_SERVICES.read_text(),
        re.M,
    ), "the patched image is not tagged v3.18.0-2"
    verify = (IMAGE_DIR / "justfile").read_text()
    assert "_internal_gateway_user" in verify, "`just verify` does not check the patch is in"


def test_gateway_password_is_the_internal_token(jobspec: str) -> None:
    found = _assignments(jobspec)
    token = found["_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN"]
    assert found["MLFLOW_TRACKING_PASSWORD"] == token, (
        "the jobs send a password the patched plugin does not accept"
    )
    assert found["MLFLOW_CRYPTO_KEK_PASSPHRASE"] != token
    config = _block(APP_SECRETS.read_text(), r'^resource "vault_kv_secret_v2" "mlflow_config"')
    for key, resource in (
        ("internal_gateway_token", "mlflow_internal_gateway_token"),
        ("kek_passphrase", "mlflow_kek_passphrase"),
    ):
        assert re.search(rf"{key}\s*=\s*random_password\.{resource}\.result", config), (
            f"default/mlflow/config has no {key} from random_password.{resource}"
        )
    for name in GATEWAY_SECRETS:
        assert name not in _env_block(jobspec), f"{name} is in the env block Nomad prints"


def test_jobs_call_the_gateway_on_loopback(jobspec: str) -> None:
    env = _env_block(jobspec)
    assert env.get("MLFLOW_GATEWAY_URI") == "http://127.0.0.1:5050"
    assert env.get("MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES") == "http,https"
    assert env.get("MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS") == "true"
    hosts = re.search(r"--allowed-hosts (\S+)", _command(jobspec))
    assert hosts and "127.0.0.1:5050" in hosts.group(1).split(","), (
        "--allowed-hosts refuses the jobs' gateway calls"
    )
    assert EDGE_HOST in hosts.group(1).split(",")


def _role_template() -> dict[str, Any]:
    role = _block(
        INFRA_OIDC.read_text(), r'^resource "vault_identity_oidc_role" "mlflow_terraform"'
    )
    name = re.search(r'^\s*name\s*=\s*"([^"]+)"', role, re.M)
    template = re.search(r"template\s*=\s*jsonencode\((\{.*\})\)", role)
    assert name and template, "the mlflow_terraform role has no name or literal template"
    assert re.search(r"client_id\s*=\s*local\.mlflow_audience", role)
    assert re.search(r"key\s*=\s*vault_identity_oidc_key\.identity_tokens\.name", role)
    hcl = template.group(1)
    claims = json.loads(re.sub(r"(\w+)\s*=", r'"\1":', hcl))
    return {"name": name.group(1), **claims}


def test_identity_role_mints_the_mlflow_audience_for_the_operator_only() -> None:
    oidc = INFRA_OIDC.read_text()
    assert re.search(r'^\s*mlflow_audience\s*=\s*"mlflow"', oidc, re.M)
    key = _block(oidc, r'^resource "vault_identity_oidc_key" "identity_tokens"')
    assert "local.mlflow_audience" in key, "the identity-token key refuses the mlflow client"
    assert _role_template()["groups"] == ["developer"]
    identity = INFRA_IDENTITY.read_text()
    policy = _block(identity, r'^resource "vault_policy" "mlflow_terraform"')
    assert "identity/oidc/token/${vault_identity_oidc_role.mlflow_terraform.name}" in policy
    group = _block(identity, r'^resource "vault_identity_group" "mlflow_terraform"')
    assert re.search(r"member_entity_ids\s*=\s*\[vault_identity_entity\.operator\.id\]", group)
    assert "vault_policy.mlflow_terraform.name" in group


def test_jobs_run_as_the_user_the_role_provisions(jobspec: str) -> None:
    assert _env_block(jobspec).get("MLFLOW_TRACKING_USERNAME") == _role_template()["email"], (
        "the jobs name a user that does not own the bifrost endpoint"
    )


def test_terraform_makes_the_endpoint_after_the_job_is_up() -> None:
    services = APP_SERVICES.read_text()
    job = _block(services, r'^resource "nomad_job" "mlflow"')
    assert re.search(r"^\s*detach\s*=\s*false", job, re.M), (
        "nomad_job.mlflow returns before the new allocation runs"
    )
    kek = re.search(r"kek_sha256\s*=\s*(.+)", job)
    assert kek and "random_password.mlflow_kek_passphrase" in kek.group(1), (
        "a new KEK passphrase does not redeploy MLflow before the endpoint is rewritten"
    )
    assert re.search(r'kek_sha256\s*=\s*"\$\{kek_sha256\}"', JOBSPEC.read_text())
    data = _block(services, r'^resource "terraform_data" "mlflow_gateway_endpoint"')
    assert re.search(r"depends_on\s*=\s*\[nomad_job\.mlflow\]", data)
    assert re.search(
        r'script\s*=\s*"\$\{path\.module\}/\.\./\.\./scripts/mlflow_gateway_endpoint\.sh"', data
    )
    role = re.search(r'token_role\s*=\s*"([^"]+)"', data)
    assert role and role.group(1) == _role_template()["name"], (
        "the script mints from a role the infrastructure root does not declare"
    )
    assert re.search(r'name\s*=\s*"bifrost"', data)
    assert re.search(r"key_sha256\s*=.*bifrost_virtual_key\.mlflow\.value", data), (
        "a new Bifrost key does not re-run the script"
    )
    commands = re.findall(r'command\s*=\s*"\$\{self\.triggers_replace\.script\} (\w+)"', data)
    assert commands == ["create", "destroy"]
    when = re.search(r"when\s*=\s*destroy", data)
    assert when, "no destroy provisioner"
    destroy = data[when.start() :]
    assert "bifrost_virtual_key" not in destroy, "a destroy provisioner may reference only self"


def test_bearer_tokens_provision_their_user(jobspec: str) -> None:
    # Terraform's identity token names terraform@mlflow.lab, a user that exists
    # only once the plugin provisions it from that token. Without this flag
    # every call the endpoint script makes gets 401
    # (spike:mlflow-gateway-endpoint/2 ran with it on).
    assert _env_block(jobspec).get("OIDC_PROVISION_ON_BEARER_AUTH") == "true"


def test_browser_provider_may_grant_admin(jobspec: str) -> None:
    # mlflow-oidc-auth grants admin from group claims only for a provider with
    # admin_source "claims", and defaults every provider not named "default" to
    # "none" (provider_registry.py:579). Without it no Vault sign-in is ever an
    # admin: no provider can be added and the Terraform-made endpoint is hidden.
    # vault-workload stays "none": Terraform's token carries the developer group.
    providers = _providers(jobspec)
    assert providers["vault"].get("admin_source") == "claims"
    assert providers["vault-workload"].get("admin_source", "none") == "none"


JOB_CAPS = {
    "MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS": "1",
    "MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS": "1",
    "MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS": "1",
}


def test_jobs_run_on_the_executor_engine(jobspec: str) -> None:
    # The default Huey engine starts one consumer process per job type, 1.64 GiB
    # at boot on arm64; the executor engine boots at about 730 MB
    # (spike:mlflow-oom/3, spike:mlflow-oom/4).
    assert _env_block(jobspec).get("MLFLOW_SERVER_JOB_EXECUTION_ENGINE") == "executor"


@pytest.mark.parametrize("name", JOB_CAPS)
def test_each_job_type_runs_one_at_a_time(jobspec: str, name: str) -> None:
    # Each defaults to 5 or 10 parallel job subprocesses of about 200 MB each.
    assert _env_block(jobspec).get(name) == JOB_CAPS[name]


def test_resources_fit_the_executor_engine(jobspec: str) -> None:
    resources = _block(jobspec, r"^\s*resources\s*\{")
    asks = dict(re.findall(r"^\s*(cpu|memory)\s*=\s*(\d+)", resources, re.M))
    assert asks == {"cpu": "1000", "memory": "1536"}
