"""Drift tests: firebat's Postgres fills the Metrics tab of OpenObserve's
Infra > Databases page.

Eval rows r1 to r5 of loop ticket `openobserve-databases-metrics`. A single
OpenTelemetry Collector job runs the contrib postgresql receiver as the
`otel_postgres` login (`pg_monitor` only). Query samples go to the
`_o2_dbm_server` log stream, which feeds Database load, and five metrics feed
the Connections, Cache hit ratio and Deadlocks panels
(spike:openobserve-databases-metrics/2). The instance is named `firebat` on
both sides: the receiver's resource processor sets it, and Alloy renames the
psycopg spans' peer address on the OpenObserve leg, because the host panels
match `host_name` against the span's `net.peer.name`
(spike:openobserve-databases-metrics/1).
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
JOBSPEC = APPS / "services" / "otel-postgres.hcl"
CONFIG = APPS / "services" / "otel-postgres" / "config.yaml"
ALLOY = INFRA / "services" / "alloy.hcl"

DB_KV = "default/otel-postgres/db"
TOKEN_KV = "default/otel-postgres/openobserve"
IMAGE = (
    "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib"
    "@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
)
ENABLED_METRICS = {
    "postgresql.backends",
    "postgresql.connection.max",
    "postgresql.blks_hit",
    "postgresql.blks_read",
    "postgresql.deadlocks",
}
# Every other metric 0.166.0 turns on by default.
DEFAULT_ON_TURNED_OFF = {
    "postgresql.bgwriter.buffers.allocated",
    "postgresql.bgwriter.buffers.writes",
    "postgresql.bgwriter.checkpoint.count",
    "postgresql.bgwriter.duration",
    "postgresql.bgwriter.maxwritten",
    "postgresql.blocks_read",
    "postgresql.commits",
    "postgresql.database.count",
    "postgresql.db_size",
    "postgresql.index.scans",
    "postgresql.index.size",
    "postgresql.operations",
    "postgresql.replication.data_delay",
    "postgresql.rollbacks",
    "postgresql.rows",
    "postgresql.table.count",
    "postgresql.table.size",
    "postgresql.table.vacuum.count",
    "postgresql.wal.age",
    "postgresql.wal.lag",
}


def _blocks(text: str, header: str) -> list[str]:
    """The bodies of every block whose opening line matches `header`, by brace depth.

    Braces inside a one-line double-quoted string do not count: services.tf
    passes `"$${"` to replace().
    """
    bodies = []
    for match in re.finditer(header, text, re.M):
        start = text.index("{", match.start())
        depth = 0
        in_string = False
        i = start
        while i < len(text):
            char = text[i]
            if in_string:
                if char == "\\":
                    i += 1
                elif char in '"\n':
                    in_string = False
            elif char == '"':
                in_string = True
            else:
                depth += {"{": 1, "}": -1}.get(char, 0)
                if depth == 0:
                    bodies.append(text[start + 1 : i])
                    break
            i += 1
        else:
            pytest.fail(f"block {header!r} never closes")
    return bodies


def _block(text: str, header: str) -> str:
    bodies = _blocks(text, header)
    if len(bodies) != 1:
        pytest.fail(f"expected one block matching {header!r}, found {len(bodies)}")
    return bodies[0]


def _attr(body: str, name: str) -> str | None:
    match = re.search(rf'^\s*{name}\s*=\s*"((?:[^"\\]|\\.)*)"', body, re.M)
    return match.group(1) if match else None


def _depends(body: str) -> set[str]:
    match = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", body)
    return {d.strip() for d in match.group(1).split(",") if d.strip()} if match else set()


def _apps(name: str) -> str:
    return (APPS / name).read_text()


# ---- r1: the monitoring login ----


def _roles_local() -> str:
    match = re.search(r"^\s*roles\s*=\s*\[([^\]]*)\]", _apps("database.tf"), re.M)
    assert match, "database.tf has no roles list"
    return match.group(1)


def test_role_is_a_login_in_the_shared_role_set() -> None:
    """The shared set gives it a login role and a random_password of its own."""
    assert '"otel_postgres"' in _roles_local()
    role = _block(_apps("database.tf"), r'^resource "postgresql_role" "role"')
    assert re.search(r"^\s*login\s*=\s*true\s*$", role, re.M)
    assert "random_password.password[each.key].result" in role


def test_role_is_granted_pg_monitor() -> None:
    grant = _block(
        _apps("database.tf"), r'^resource "postgresql_grant_role" "otel_postgres_monitor"'
    )
    assert re.search(
        r'^\s*role\s*=\s*postgresql_role\.role\["otel_postgres"\]\.name\s*$', grant, re.M
    )
    assert _attr(grant, "grant_role") == "pg_monitor"


def test_role_names_its_pg_monitor_membership_too() -> None:
    """postgresql_role reconciles roles to what it names, so leaving roles unset
    strips the grant above on every apply."""
    role = _block(_apps("database.tf"), r'^resource "postgresql_role" "role"')
    assert re.search(
        r"^\s*roles\s*=\s*lookup\(local\.role_memberships,\s*each\.key,\s*\[\]\)\s*$",
        role,
        re.M,
    )
    memberships = re.search(r"^\s*role_memberships\s*=\s*\{([^}]*)\}", _apps("database.tf"), re.M)
    assert memberships, "database.tf has no role_memberships map"
    assert re.search(r'^\s*otel_postgres\s*=\s*\["pg_monitor"\]\s*$', memberships.group(1), re.M)


def test_role_owns_no_database_and_reads_no_table() -> None:
    db = _apps("database.tf")
    databases = _block(db, r"^\s*databases\s*=\s*\{")
    assert "otel_postgres" not in databases
    assert "otel_postgres" not in _block(db, r'^resource "postgresql_grant" "reader"')


def test_role_credential_is_written_to_its_kv_path() -> None:
    kv = _block(
        _apps("secrets.tf"), r'^resource "vault_kv_secret_v2" "otel_postgres_db_credentials"'
    )
    assert _attr(kv, "name") == DB_KV
    assert re.search(r'username\s*=\s*postgresql_role\.role\["otel_postgres"\]\.name', kv)
    assert re.search(r'password\s*=\s*random_password\.password\["otel_postgres"\]\.result', kv)


# ---- r2: the ingest token ----


def _token_kv() -> str:
    return _block(
        _apps("secrets.tf"), r'^resource "vault_kv_secret_v2" "otel_postgres_openobserve"'
    )


def _token_copy() -> str:
    return _block(
        _apps("secrets.tf"), r'^resource "terraform_data" "openobserve_otel_postgres_token"'
    )


def test_token_placeholder_is_non_empty_and_not_a_real_token() -> None:
    kv = _token_kv()
    assert _attr(kv, "name") == TOKEN_KV
    token = re.search(r'token\s*=\s*"([^"]*)"', kv)
    assert token and token.group(1) and not token.group(1).startswith("o2oi_")


def test_token_placeholder_ignores_changes_and_never_reads_back() -> None:
    kv = _token_kv()
    assert re.search(r"ignore_changes\s*=\s*\[\s*data_json\s*\]", kv)
    assert re.search(r"^\s*disable_read\s*=\s*true\s*$", kv, re.M)


def test_token_copy_runs_the_mint_script_with_the_alloy_name_and_its_path() -> None:
    provisioner = _block(_token_copy(), r'^\s*provisioner "local-exec"')
    assert "scripts/openobserve_mint_ingest_token.sh" in provisioner
    assert "vault_kv_secret_v2.openobserve_root.name" in provisioner
    assert "vault_kv_secret_v2.otel_postgres_openobserve.name" in provisioner
    assert re.findall(r'"((?:[^"\\]|\\.)*)"', provisioner)[-1] == "alloy"


def test_token_copy_runs_on_every_apply_after_alloys_token() -> None:
    """Two runs in parallel after a wipe would both POST, and the second gets 400."""
    copy = _token_copy()
    assert re.search(r"^\s*triggers_replace\s*=\s*timestamp\(\)\s*$", copy, re.M)
    assert "terraform_data.openobserve_alloy_token" in _depends(copy)


def test_token_copy_puts_no_secret_on_its_command_line() -> None:
    provisioner = _block(_token_copy(), r'^\s*provisioner "local-exec"')
    assert ".result" not in provisioner
    assert "password" not in provisioner
    assert "o2oi_" not in provisioner


# ---- r3: the job ----


@pytest.fixture(scope="module")
def jobspec() -> str:
    if not JOBSPEC.exists():
        pytest.fail(f"{JOBSPEC.relative_to(REPO_ROOT)} does not exist")
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def task(jobspec: str) -> str:
    return _block(jobspec, r'^\s*task "otel-postgres"')


@pytest.fixture(scope="module")
def job_call() -> str:
    return _block(_apps("services.tf"), r'^resource "nomad_job" "otel_postgres"')


def test_job_is_one_service_allocation_off_firebat(jobspec: str) -> None:
    assert re.search(r'^job "otel-postgres"', jobspec, re.M)
    assert _attr(jobspec, "type") == "service"
    assert _attr(jobspec, "namespace") == "default"
    group = _block(jobspec, r'^\s*group "otel-postgres"')
    assert re.search(r"^\s*count\s*=\s*1\s*$", group, re.M)
    constraint = _block(group, r"^\s*constraint\s*\{")
    assert _attr(constraint, "attribute") == "$${attr.unique.hostname}"
    assert _attr(constraint, "value") not in {None, "firebat"}


def test_job_image_is_the_contrib_index_pinned_by_digest(task: str) -> None:
    assert _attr(_block(task, r"^\s*config\s*\{"), "image") == IMAGE


def test_job_memory_is_a_hard_128_with_gomemlimit(task: str) -> None:
    resources = _block(task, r"^\s*resources\s*\{")
    assert re.search(r"^\s*memory\s*=\s*128\s*$", resources, re.M)
    assert "memory_max" not in task
    assert _attr(_block(task, r"^\s*env\s*\{"), "GOMEMLIMIT") == "100MiB"


def test_job_reads_the_yaml_file(job_call: str, task: str) -> None:
    assert "services/otel-postgres.hcl" in job_call
    assert re.search(r'file\("\$\{path\.module\}/services/otel-postgres/config\.yaml"\)', job_call)
    templates = _blocks(task, r"^\s*template\s*\{")
    [config] = [t for t in templates if "${config_yaml}" in t]
    assert _attr(config, "destination") == "local/config.yaml"
    assert '"--config=/local/config.yaml"' in _block(task, r"^\s*config\s*\{")


def test_job_secrets_render_from_vault_into_an_env_file(job_call: str, task: str) -> None:
    templates = _blocks(task, r"^\s*template\s*\{")
    [env] = [t for t in templates if re.search(r"^\s*env\s*=\s*true\s*$", t, re.M)]
    assert _attr(env, "destination") == "secrets/collector.env"
    assert re.search(
        r'PG_PASSWORD=\{\{ with secret "\$\{db_secret\}" \}\}\{\{ \.Data\.data\.password \}\}', env
    )
    assert re.search(
        r'O2_TOKEN=\{\{ with secret "\$\{openobserve_token_secret\}" \}\}'
        r"\{\{ \.Data\.data\.token \}\}",
        env,
    )
    assert re.search(
        r"db_secret\s*=\s*vault_kv_secret_v2\.otel_postgres_db_credentials\.path", job_call
    )
    assert re.search(
        r"openobserve_token_secret\s*=\s*vault_kv_secret_v2\.otel_postgres_openobserve\.path",
        job_call,
    )


def test_job_waits_for_the_token_copy(job_call: str) -> None:
    assert "terraform_data.openobserve_otel_postgres_token" in _depends(job_call)


# ---- r4: the collector config ----


@pytest.fixture(scope="module")
def raw_config() -> str:
    if not CONFIG.exists():
        pytest.fail(f"{CONFIG.relative_to(REPO_ROOT)} does not exist")
    return CONFIG.read_text()


@pytest.fixture(scope="module")
def config(raw_config: str) -> dict[str, Any]:
    parsed = yaml.safe_load(raw_config)
    assert isinstance(parsed, dict)
    return parsed


@pytest.fixture(scope="module")
def receiver(config: dict[str, Any]) -> dict[str, Any]:
    assert list(config["receivers"]) == ["postgresql"]
    found: dict[str, Any] = config["receivers"]["postgresql"]
    return found


def test_config_scrapes_firebat_every_60s_as_the_monitoring_login(receiver: dict[str, Any]) -> None:
    """60 s, not the 10 s default: the condition the operator accepted R4 on."""
    assert receiver["endpoint"] == "192.168.2.30:5432"
    assert receiver["collection_interval"] == "60s"
    assert receiver["username"] == "otel_postgres"
    assert receiver["password"] == "${env:PG_PASSWORD}"


def test_config_enables_exactly_the_metrics_the_tab_reads(receiver: dict[str, Any]) -> None:
    metrics = receiver["metrics"]
    assert all(set(s) == {"enabled"} for s in metrics.values())
    assert {n for n, s in metrics.items() if s["enabled"]} == ENABLED_METRICS
    assert {n for n, s in metrics.items() if not s["enabled"]} == DEFAULT_ON_TURNED_OFF


def test_config_sends_query_samples_and_no_top_queries(receiver: dict[str, Any]) -> None:
    """top_query needs pg_stat_statements, which is not installed."""
    assert receiver["events"] == {
        "db.server.query_sample": {"enabled": True},
        "db.server.top_query": {"enabled": False},
    }
    assert "top_query_collection" not in receiver


def test_config_puts_memory_limiter_first(config: dict[str, Any]) -> None:
    pipelines = config["service"]["pipelines"]
    assert set(pipelines) == {"metrics", "logs"}
    for pipeline in pipelines.values():
        assert pipeline["receivers"] == ["postgresql"]
        assert pipeline["processors"][0] == "memory_limiter"
        assert "resource/instance" in pipeline["processors"]
    assert config["processors"]["memory_limiter"]["limit_mib"] == 100


def test_config_names_the_instance_firebat(config: dict[str, Any]) -> None:
    attributes = {
        a["key"]: (a["value"], a["action"])
        for a in config["processors"]["resource/instance"]["attributes"]
    }
    assert attributes == {
        "server.address": ("firebat", "upsert"),
        "service.instance.id": ("firebat:5432", "upsert"),
    }


def test_config_sends_logs_to_the_dbm_stream_and_metrics_to_otlp(config: dict[str, Any]) -> None:
    exporters = config["exporters"]
    pipelines = config["service"]["pipelines"]
    [logs] = pipelines["logs"]["exporters"]
    [metrics] = pipelines["metrics"]["exporters"]
    assert exporters[logs]["logs_endpoint"] == "http://192.168.2.29:5080/api/default/v1/logs"
    assert exporters[logs]["headers"] == {"stream-name": "_o2_dbm_server"}
    assert exporters[metrics]["endpoint"] == "http://192.168.2.29:5080/api/default"
    for name in (logs, metrics):
        assert exporters[name]["auth"] == {"authenticator": "basic_auth/openobserve"}


def test_config_basic_auth_password_comes_from_env(config: dict[str, Any]) -> None:
    auth = config["extensions"]["basic_auth/openobserve"]["client_auth"]
    assert auth == {"username": "alloy", "password": "${env:O2_TOKEN}"}
    assert config["service"]["extensions"] == ["basic_auth/openobserve"]


def test_config_holds_no_secret_and_no_template(raw_config: str) -> None:
    """Nomad renders the file as a template, so `{{` would be read as one."""
    assert "o2oi_" not in raw_config
    assert "{{" not in raw_config
    secrets = re.findall(r"(?:password|token)\s*:\s*(\S+)", raw_config, re.I)
    assert secrets and all(s.startswith("${env:") for s in secrets)


# ---- r5: one instance name ----


@pytest.fixture(scope="module")
def alloy() -> str:
    return ALLOY.read_text()


@pytest.fixture(scope="module")
def openobserve_transform(alloy: str) -> str:
    return _block(alloy, r'^\s*otelcol\.processor\.transform "openobserve"')


def _db_client_statements(transform: str) -> list[str]:
    return [
        s for s in re.findall(r"`([^`]*)`", transform) if '"firebat"' in s or "192.168.2.30" in s
    ]


def test_rename_sets_net_peer_name_on_database_client_spans(openobserve_transform: str) -> None:
    statements = _db_client_statements(openobserve_transform)
    [peer] = [s for s in statements if s.startswith('set(attributes["net.peer.name"]')]
    assert peer.startswith('set(attributes["net.peer.name"], "firebat") where ')
    assert "kind == SPAN_KIND_CLIENT" in peer
    assert 'attributes["db.system"] != nil' in peer
    assert 'attributes["net.peer.name"] == "192.168.2.30"' in peer


def test_rename_sets_server_address_only_where_present(openobserve_transform: str) -> None:
    statements = _db_client_statements(openobserve_transform)
    [server] = [s for s in statements if s.startswith('set(attributes["server.address"]')]
    assert server.startswith('set(attributes["server.address"], "firebat") where ')
    assert "kind == SPAN_KIND_CLIENT" in server
    assert 'attributes["db.system"] != nil' in server
    assert 'attributes["server.address"] == "192.168.2.30"' in server
    assert len(statements) == 2


def test_rename_leaves_the_tempo_leg_raw(alloy: str) -> None:
    batch = _block(alloy, r'^\s*otelcol\.processor\.batch "default"')
    traces = re.search(r"traces\s*=\s*\[([^\]]*)\]", batch)
    assert traces
    assert {t.strip() for t in traces.group(1).split(",")} == {
        "otelcol.exporter.otlp.tempo.input",
        "otelcol.processor.transform.openobserve.input",
    }
