"""Dex bridges Vault sign-in into OpenObserve, which cannot read Vault's token.

Loop ticket `openobserve-dex-signin`. OpenObserve's only SSO is O2_DEX_*, and
it decodes the access token as a JWT, which Vault's opaque `hvb.` token is not
(spike:openobserve-enterprise/3 and 4). Dex runs on ubuntu on Postgres with the
public issuer, behind the edge (spike:openobserve-enterprise/11). Its config is
a native YAML file with no secret in it: Dex expands $VAR in its storage and
connector config, and reads the static client's secret from secretEnv.
oauth2-proxy-openobserve still guards openobserve.lab until the follow-up
ticket `openobserve-proxy-removal`.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
INFRA = REPO_ROOT / "deployments" / "infrastructure"
DEX_JOBSPEC = APPS / "services" / "dex.hcl"
DEX_CONFIG = APPS / "services" / "dex" / "config.yaml"
OPENOBSERVE_JOBSPEC = APPS / "services" / "openobserve.hcl"

ISSUER = "https://dex.lab.orangecluster.nl/dex"
CALLBACK = f"{ISSUER}/callback"
OPENOBSERVE_REDIRECT = "https://openobserve.lab.orangecluster.nl/config/redirect"
VAULT_ISSUER = "https://vault.lab.orangecluster.nl/v1/identity/oidc/provider/lab"
SECRET_ENV = {"DEX_DB_USER", "DEX_DB_PASSWORD", "DEX_VAULT_CLIENT_ID", "DEX_VAULT_CLIENT_SECRET"}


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


def _services_tf() -> str:
    return (APPS / "services.tf").read_text()


def _locals(text: str) -> dict[str, str]:
    """Every `name = "literal"` assignment in `text`."""
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"$]*)"\s*$', text, re.M))


@pytest.fixture(scope="module")
def jobspec() -> str:
    return DEX_JOBSPEC.read_text()


@pytest.fixture(scope="module")
def config() -> dict[str, Any]:
    """config.yaml with every Terraform variable filled from the dex job block."""
    job = _block(_services_tf(), r'^resource "nomad_job" "dex"')
    values = {
        "postgres_host": "192.168.2.30",
        "dex_issuer": ISSUER,
        "openobserve_redirect_url": OPENOBSERVE_REDIRECT,
        "vault_oidc_issuer": VAULT_ISSUER,
    }
    text = DEX_CONFIG.read_text()
    names = set(re.findall(r"\$\{(\w+)\}", text))
    assert names <= set(values), f"config.yaml takes variables the test does not know: {names}"
    for name in names:
        assert re.search(rf"^\s*{name}\s*=", job, re.M), f"nomad_job.dex passes no {name}"
        text = text.replace("${" + name + "}", values[name])
    assert re.search(r"dex_issuer\s*=\s*local\.dex_issuer", job)
    assert re.search(r"openobserve_redirect_url\s*=\s*local\.openobserve_dex_redirect_url", job)
    assert re.search(r"vault_oidc_issuer\s*=\s*local\.vault_oidc_issuer", job)
    loaded: dict[str, Any] = yaml.safe_load(text)
    return loaded


# ---- the config file ----


def test_config_issuer_is_the_public_edge_url(config: dict[str, Any]) -> None:
    assert config["issuer"] == ISSUER


def test_config_storage_is_postgres_database_dex(config: dict[str, Any]) -> None:
    storage = config["storage"]
    assert storage["type"] == "postgres"
    assert storage["config"]["database"] == "dex"
    assert storage["config"]["port"] == 5432


def test_config_file_holds_no_secret(config: dict[str, Any]) -> None:
    storage = config["storage"]["config"]
    assert storage["user"] == "$DEX_DB_USER"
    assert storage["password"] == "$DEX_DB_PASSWORD"
    [connector] = config["connectors"]
    assert connector["config"]["clientID"] == "$DEX_VAULT_CLIENT_ID"
    assert connector["config"]["clientSecret"] == "$DEX_VAULT_CLIENT_SECRET"
    [client] = config["staticClients"]
    assert "secret" not in client
    assert client["secretEnv"] == "DEX_OPENOBSERVE_CLIENT_SECRET"


def test_config_one_client_with_the_openobserve_redirect(config: dict[str, Any]) -> None:
    [client] = config["staticClients"]
    assert client["id"] == "openobserve"
    assert client["redirectURIs"] == [OPENOBSERVE_REDIRECT]


def test_config_one_connector_to_the_lab_provider(config: dict[str, Any]) -> None:
    [connector] = config["connectors"]
    assert connector["type"] == "oidc"
    assert connector["config"]["issuer"] == VAULT_ISSUER
    assert connector["config"]["redirectURI"] == CALLBACK
    assert set(connector["config"]["scopes"]) == {"openid", "email", "groups"}
    assert connector["config"]["insecureEnableGroups"] is True


def test_config_web_on_5556_and_telemetry_on_loopback(config: dict[str, Any]) -> None:
    assert config["web"] == {"http": "0.0.0.0:5556"}
    assert config["telemetry"]["http"].startswith("127.0.0.1:")


def test_config_is_round_tripped_by_terraform() -> None:
    job = _block(_services_tf(), r'^resource "nomad_job" "dex"')
    assert re.search(
        r"yamlencode\(yamldecode\(templatefile\(\s*\"\$\{path\.module\}/services/dex/config\.yaml\"",
        job,
    )


# ---- the jobspec ----


def test_job_runs_on_ubuntu_with_host_networking(jobspec: str) -> None:
    assert re.search(r'^job "dex"', jobspec, re.M)
    constraint = _block(jobspec, r"^\s*constraint\s*\{")
    assert re.search(r'value\s*=\s*"ubuntu"', constraint)
    assert re.search(r'network_mode\s*=\s*"host"', jobspec)
    assert re.search(r'port "http"\s*\{\s*static\s*=\s*5556', jobspec)


def test_job_image_is_dex_pinned_by_digest_alone(jobspec: str) -> None:
    assert re.search(r'image\s*=\s*"ghcr\.io/dexidp/dex@sha256:[0-9a-f]{64}"', jobspec)


def test_job_secrets_reach_env_from_paths_under_dex(jobspec: str) -> None:
    template = next(
        t
        for t in re.findall(r"template\s*\{(.*?)\n\s*\}\n", jobspec, re.S)
        if "env         = true" in t
    )
    for name in SECRET_ENV | {"DEX_OPENOBSERVE_CLIENT_SECRET"}:
        assert re.search(rf"^\s*{name}=\{{\{{ \.Data\.data\.\w+ \}}\}}$", template, re.M), name
    job = _block(_services_tf(), r'^resource "nomad_job" "dex"')
    secrets = (APPS / "secrets.tf").read_text()
    for var in ("db_secret", "openobserve_client_secret"):
        ref = re.search(rf"{var}\s*=\s*vault_kv_secret_v2\.(\w+)\.path", job)
        assert ref, var
        block = _block(secrets, rf'^resource "vault_kv_secret_v2" "{ref.group(1)}"')
        assert re.search(r'name\s*=\s*"default/dex/', block), var
    assert re.search(
        r'vault_client_secret\s*=\s*"\$\{var\.secret_mount\}/data/default/dex/vault-client"', job
    )


def test_job_health_check_reads_readiness_on_loopback(jobspec: str) -> None:
    service = _block(jobspec, r"^\s*service\s*\{")
    assert re.search(r'address\s*=\s*"127\.0\.0\.1"', service)
    assert re.search(r'path\s*=\s*"/healthz/ready"', service)


# ---- Postgres and secrets ----


def test_postgres_role_and_database_dex() -> None:
    database = (APPS / "database.tf").read_text()
    roles = _block(database, r"^locals\s*\{")
    assert '"dex"' in roles.split("role_memberships")[0]
    dex = _block(database, r"^\s*dex\s*=")
    assert re.search(r'owner\s*=\s*"dex"', dex)


def test_postgres_login_and_client_secret_copies() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    assert re.search(r'^resource "random_password" "dex_openobserve_client"', secrets, re.M)
    copies = {
        name: _block(secrets, rf'^resource "vault_kv_secret_v2" "{name}"')
        for name in ("dex_openobserve_client", "openobserve_dex_client")
    }
    paths = set(re.findall(r'name\s*=\s*"([^"]+)"', "\n".join(copies.values())))
    assert paths == {"default/dex/openobserve-client", "default/openobserve/dex"}
    for block in copies.values():
        assert "random_password.dex_openobserve_client.result" in block
    login = _block(secrets, r'^resource "vault_kv_secret_v2" "dex_db_credentials"')
    assert re.search(r'name\s*=\s*"default/dex/postgres"', login)
    assert 'postgresql_role.role["dex"].name' in login
    assert 'random_password.password["dex"].result' in login


# ---- OpenObserve's side ----


@pytest.fixture(scope="module")
def openobserve_env() -> dict[str, str]:
    task = _block(OPENOBSERVE_JOBSPEC.read_text(), r'^\s*task "openobserve"')
    env = _block(task, r"^\s*env\s*\{")
    return dict(re.findall(r'^\s*([A-Z0-9_]+)\s*=\s*"([^"]*)"', env, re.M))


def test_openobserve_signs_in_through_dex_at_the_public_issuer(
    openobserve_env: dict[str, str],
) -> None:
    assert openobserve_env["O2_DEX_ENABLED"] == "true"
    assert openobserve_env["O2_DEX_BASE_URL"] == "${dex_issuer}"
    assert openobserve_env["O2_DEX_CLIENT_ID"] == "openobserve"
    assert openobserve_env["O2_DEX_REDIRECT_URL"] == "${dex_redirect_url}"
    job = _block(_services_tf(), r'^resource "nomad_job" "openobserve"')
    assert re.search(r"dex_issuer\s*=\s*local\.dex_issuer", job)
    assert re.search(r"dex_redirect_url\s*=\s*local\.openobserve_dex_redirect_url", job)
    assert _locals(_services_tf())["dex_issuer"] == ISSUER
    assert _locals(_services_tf())["openobserve_dex_redirect_url"] == OPENOBSERVE_REDIRECT


def test_openobserve_keeps_the_root_password_login(openobserve_env: dict[str, str]) -> None:
    assert openobserve_env["O2_DEX_NATIVE_LOGIN_ENABLED"] == "true"


def test_openobserve_maps_groups_to_custom_roles_with_viewer_by_default(
    openobserve_env: dict[str, str],
) -> None:
    assert openobserve_env["O2_MAP_GROUP_TO_ROLE"] == "true"
    assert openobserve_env["O2_DEX_GROUP_CLAIM"] == "groups"
    assert openobserve_env["O2_DEX_DEFAULT_ROLE"] == "viewer"
    assert openobserve_env["O2_DEX_DEFAULT_ORG"] == "default"


def test_openobserve_reads_its_client_secret_from_its_own_path() -> None:
    task = _block(OPENOBSERVE_JOBSPEC.read_text(), r'^\s*task "openobserve"')
    secret = '{{ with secret "${dex_client_secret}" }}{{ .Data.data.secret }}{{ end }}'
    assert f'O2_DEX_CLIENT_SECRET="{secret}"' in task
    job = _block(_services_tf(), r'^resource "nomad_job" "openobserve"')
    assert re.search(
        r"dex_client_secret\s*=\s*vault_kv_secret_v2\.openobserve_dex_client\.path", job
    )


# ---- the Vault side ----


def test_vault_has_a_confidential_dex_client_for_operators() -> None:
    oidc = (INFRA / "oidc.tf").read_text()
    client = _block(oidc, r'^resource "vault_identity_oidc_client" "dex"')
    assert re.search(r'client_type\s*=\s*"confidential"', client)
    assert re.search(r"redirect_uris\s*=\s*\[\s*local\.dex_redirect_url,?\s*\]", client)
    assert _locals(oidc)["dex_redirect_url"] == CALLBACK
    assert "vault_identity_oidc_assignment.operators.name" in client
    providers = _block(oidc, r"^locals\s*\{\s*\n\s*oidc_provider_client_ids")
    assert "vault_identity_oidc_client.dex.client_id" in providers
    assert re.search(r'^resource "vault_identity_oidc_key_allowed_client_id" "dex"', oidc, re.M)


def test_vault_client_is_written_under_dexs_prefix() -> None:
    secrets = (INFRA / "secrets.tf").read_text()
    kv = _block(secrets, r'^resource "vault_kv_secret_v2" "dex_vault_client"')
    assert re.search(r'name\s*=\s*"default/dex/vault-client"', kv)
    assert "vault_identity_oidc_client.dex.client_id" in kv
    assert "vault_identity_oidc_client.dex.client_secret" in kv


def test_vault_group_fulladmin_holds_the_operator_and_no_policy() -> None:
    identity = (INFRA / "identity.tf").read_text()
    group = _block(identity, r'^resource "vault_identity_group" "fulladmin"')
    assert re.search(r'name\s*=\s*"fulladmin"', group)
    assert re.search(r"policies\s*=\s*\[\]", group)
    assert "vault_identity_entity.operator.id" in group


# ---- the firewall ----


def test_edge_firewall_admits_only_haproxy_to_dex() -> None:
    rules = _block(_services_tf(), r"^\s*dex\s*=\s*\{")
    assert re.search(r'host\s*=\s*"192\.168\.2\.47"', rules)
    assert re.findall(r'"(allow [^"]+)"', rules) == [
        "allow from 192.168.2.30 to any port 5556 proto tcp"
    ]
