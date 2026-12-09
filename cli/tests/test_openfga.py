"""Drift tests: OpenFGA holds OpenObserve's role bindings on Postgres, reachable
only from its own node.

From eval rows r2 and r3 of loop ticket `openobserve-enterprise`. OpenFGA
listens on every address by default for HTTP, gRPC, metrics and the
playground, so each listener is pinned to loopback here. Memory storage would
drop every role binding on restart (spike:openobserve-enterprise/6).
"""

import re
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENTS = REPO_ROOT / "deployments"
APPS = DEPLOYMENTS / "applications"
JOBSPEC = APPS / "services" / "openfga.hcl"

LISTENERS = ("OPENFGA_HTTP_ADDR", "OPENFGA_GRPC_ADDR", "OPENFGA_METRICS_ADDR")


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


def _env_lines(text: str) -> dict[str, str]:
    """Every `NAME = "value"` attribute and `NAME=value` template line in `text`."""
    found = dict(re.findall(r'^\s*([A-Z_][A-Z0-9_]*)\s*=\s*"([^"]*)"', text, re.M))
    found.update(re.findall(r"^\s*([A-Z_][A-Z0-9_]*)=(.*)$", text, re.M))
    return found


@pytest.fixture(scope="module")
def jobspec() -> str:
    if not JOBSPEC.exists():
        pytest.fail(f"{JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def server(jobspec: str) -> str:
    return _block(jobspec, r'^\s*task "openfga"')


@pytest.fixture(scope="module")
def migrate(jobspec: str) -> str:
    return _block(jobspec, r'^\s*task "migrate"')


def test_job_runs_on_orangepi4a_with_host_networking(jobspec: str, server: str) -> None:
    assert re.search(r'^job "openfga"', jobspec, re.M)
    constraint = _block(jobspec, r"^\s*constraint\s*\{")
    assert re.search(r'value\s*=\s*"orangepi4a"', constraint)
    assert re.search(r'network_mode\s*=\s*"host"', server)


@pytest.mark.parametrize("name", LISTENERS)
def test_listener_binds_only_loopback(server: str, name: str) -> None:
    value = _env_lines(server).get(name, "")
    assert re.fullmatch(r"127\.0\.0\.1:\d+", value), f"{name}={value!r}"


def test_playground_is_off(server: str) -> None:
    assert _env_lines(server).get("OPENFGA_PLAYGROUND_ENABLED") == "false"


@pytest.mark.parametrize("task", ["server", "migrate"])
def test_datastore_is_postgres_from_vault(task: str, request: pytest.FixtureRequest) -> None:
    body: str = request.getfixturevalue(task)
    env = _env_lines(body)
    assert env.get("OPENFGA_DATASTORE_ENGINE") == "postgres"
    uri = env.get("OPENFGA_DATASTORE_URI", "")
    assert uri.startswith("postgres://"), uri
    assert "{{ .Data.data.password }}" in uri
    assert re.search(r'with secret "\$\{db_secret\}"', body)


def test_migrate_runs_as_a_prestart_task(migrate: str) -> None:
    lifecycle = _block(migrate, r"^\s*lifecycle\s*\{")
    assert re.search(r'hook\s*=\s*"prestart"', lifecycle)
    assert not re.search(r"sidecar\s*=\s*true", lifecycle)
    assert re.search(r'args\s*=\s*\["migrate"\]', migrate)


def test_no_datastore_password_literal_in_deployments() -> None:
    for path in [JOBSPEC, *APPS.glob("*.tf")]:
        assert not re.search(r"postgres://[^\s\"{$]+:[^\s\"{$]+@", path.read_text()), path


def test_database_and_role_are_provisioned() -> None:
    text = (APPS / "database.tf").read_text()
    roles = re.search(r"roles\s*=\s*\[(.*?)\]", text, re.S)
    assert roles and '"openfga"' in roles.group(1)
    databases = _block(text, r"^\s*databases\s*=")
    assert re.search(r'openfga\s*=\s*\{[^}]*owner\s*=\s*"openfga"', databases, re.S)


def test_secret_writes_credentials_under_the_jobs_own_prefix() -> None:
    header = r'^resource "vault_kv_secret_v2" "openfga_db_credentials"'
    secret = _block((APPS / "secrets.tf").read_text(), header)
    assert re.search(r'name\s*=\s*"default/openfga/postgres"', secret)
    assert 'postgresql_role.role["openfga"].name' in secret
    assert 'random_password.password["openfga"].result' in secret


def test_order_openobserve_registers_after_openfga_is_healthy() -> None:
    services = (APPS / "services.tf").read_text()
    openfga = _block(services, r'^resource "nomad_job" "openfga"')
    assert re.search(r"detach\s*=\s*false", openfga)
    assert "vault_kv_secret_v2.openfga_db_credentials.path" in openfga
    openobserve = _block(services, r'^resource "nomad_job" "openobserve"')
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", openobserve)
    assert depends and "nomad_job.openfga" in depends.group(1)
