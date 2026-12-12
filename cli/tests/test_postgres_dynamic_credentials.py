"""Bifrost logs in to Postgres as a user Vault mints per lease.

Loop ticket `postgres-dynamic-credentials`, ADR 0005. The applications root
mounts Vault's database engine at `postgres`, authenticates it as
`vault-dbengine-admin` through the write-only chain, and mints one user per
lease for every job in `local.postgres_dynamic_consumers`. Each minted user is
a member of the job's owner role and runs `SET ROLE` to it on login, so every
object it creates belongs to the owner and revocation can drop it
(spike:postgres-dynamic-credentials/4). The per-job
policy and JWT role live in the infrastructure root, beside the Redis
engine's, and its consumer list must name the same jobs.
"""

import re
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
INFRA = REPO_ROOT / "deployments" / "infrastructure"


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


def _database_tf() -> str:
    return (APPS / "database.tf").read_text()


def _consumers() -> dict[str, str]:
    """`local.postgres_dynamic_consumers` as job id -> owner role."""
    body = _block(_database_tf(), r"^\s*postgres_dynamic_consumers\s*=")
    found = dict(re.findall(r"^\s*([\w-]+)\s*=\s*\{\s*owner\s*=\s*\"([\w-]+)\"\s*\}", body, re.M))
    assert found, "local.postgres_dynamic_consumers names no consumer"
    return found


def test_bifrost_is_a_consumer_of_its_own_role() -> None:
    assert _consumers()["bifrost"] == "bifrost"


# ---- the engine and its admin (r1) ----


def test_engine_mount_is_postgres_of_type_database() -> None:
    mount = _block(_database_tf(), r'^resource "vault_mount" "postgres"')
    assert re.search(r'^\s*path\s*=\s*"postgres"', mount, re.M)
    assert re.search(r'^\s*type\s*=\s*"database"', mount, re.M)


def test_engine_admin_is_a_write_only_createrole_login() -> None:
    admin = _block(_database_tf(), r'^resource "postgresql_role" "vault_dbengine_admin"')
    assert re.search(r'^\s*name\s*=\s*"vault-dbengine-admin"', admin, re.M)
    assert re.search(r"^\s*login\s*=\s*true", admin, re.M)
    assert re.search(r"^\s*create_role\s*=\s*true", admin, re.M)
    assert re.search(
        r"^\s*password_wo\s*=\s*ephemeral\.random_password\.postgres_admin\.result", admin, re.M
    )
    assert re.search(
        r"^\s*password_wo_version\s*=\s*local\.postgres_admin_password_version", admin, re.M
    )
    assert not re.search(r"^\s*password\s*=", admin, re.M)


def test_engine_admin_names_no_roles_and_ignores_them() -> None:
    admin = _block(_database_tf(), r'^resource "postgresql_role" "vault_dbengine_admin"')
    assert not re.search(r"^\s*roles\s*=", admin, re.M)
    assert re.search(r"ignore_changes\s*=\s*\[\s*roles\s*\]", admin)


def test_engine_admin_password_is_ephemeral_never_a_resource() -> None:
    text = _database_tf()
    assert re.search(r'^ephemeral "random_password" "postgres_admin"', text, re.M)
    assert not re.search(r'^resource "random_password" "postgres_admin"', text, re.M)


def test_engine_admin_holds_admin_option_on_every_owner() -> None:
    grant = _block(_database_tf(), r'^resource "postgresql_grant_role" "vault_dbengine_admin"')
    assert re.search(r"^\s*for_each\s*=\s*local\.postgres_dynamic_owners", grant, re.M)
    assert re.search(r"^\s*role\s*=\s*postgresql_role\.vault_dbengine_admin\.name", grant, re.M)
    assert re.search(r"^\s*with_admin_option\s*=\s*true", grant, re.M)
    assert re.search(
        r"^\s*postgres_dynamic_owners\s*=\s*toset\("
        r"\[for \w+ in local\.postgres_dynamic_consumers : \w+\.owner\]\)",
        _database_tf(),
        re.M,
    )


def test_engine_connection_authenticates_as_the_admin_write_only() -> None:
    conn = _block(
        _database_tf(), r'^resource "vault_database_secret_backend_connection" "postgres"'
    )
    assert re.search(r"^\s*backend\s*=\s*vault_mount\.postgres\.path", conn, re.M)
    assert re.search(
        r"^\s*allowed_roles\s*=\s*keys\(local\.postgres_dynamic_consumers\)", conn, re.M
    )
    pg = _block(conn, r"^\s*postgresql\s*\{")
    assert "{{username}}:{{password}}@" in pg
    assert re.search(r"^\s*username\s*=\s*postgresql_role\.vault_dbengine_admin\.name", pg, re.M)
    assert re.search(
        r"^\s*password_wo\s*=\s*ephemeral\.random_password\.postgres_admin\.result", pg, re.M
    )
    assert re.search(
        r"^\s*password_wo_version\s*=\s*local\.postgres_admin_password_version", pg, re.M
    )
    assert not re.search(r"^\s*password\s*=", pg, re.M)


def test_engine_admin_kv_copy_is_write_only_and_never_read_back() -> None:
    kv = _block(
        (APPS / "secrets.tf").read_text(), r'^resource "vault_kv_secret_v2" "postgres_admin"'
    )
    assert re.search(r'^\s*name\s*=\s*"default/postgres/vault-dbengine-admin"', kv, re.M)
    assert re.search(r"^\s*disable_read\s*=\s*true", kv, re.M)
    assert "ephemeral.random_password.postgres_admin.result" in _block(
        kv, r"data_json_wo\s*=\s*jsonencode\("
    )
    assert re.search(
        r"^\s*data_json_wo_version\s*=\s*local\.postgres_admin_password_version", kv, re.M
    )
    assert not re.search(r"^\s*data_json\s*=", kv, re.M)


# ---- the database roles (r2) ----


def test_creation_statements_join_and_set_role_to_the_owner() -> None:
    role = _block(_database_tf(), r'^resource "vault_database_secret_backend_role" "postgres"')
    assert re.search(r"^\s*for_each\s*=\s*local\.postgres_dynamic_consumers", role, re.M)
    assert re.search(r"^\s*name\s*=\s*each\.key", role, re.M)
    owner = r'\\"\$\{postgresql_role\.role\[each\.value\.owner\]\.name\}\\"'
    create = (
        r"CREATE ROLE \\\"\{\{name\}\}\\\" WITH LOGIN PASSWORD '\{\{password\}\}' "
        r"VALID UNTIL '\{\{expiration\}\}' IN ROLE " + owner
    )
    assert re.search(create, role), "no CREATE ROLE ... IN ROLE <owner> statement"
    assert re.search(r"ALTER ROLE \\\"\{\{name\}\}\\\" SET ROLE " + owner, role), (
        "no SET ROLE statement"
    )


def test_creation_ttls_renew_hourly_and_remint_monthly() -> None:
    role = _block(_database_tf(), r'^resource "vault_database_secret_backend_role" "postgres"')
    assert re.search(r"^\s*default_ttl\s*=\s*3600\b", role, re.M)
    assert re.search(r"^\s*max_ttl\s*=\s*2592000\b", role, re.M)


# ---- the static credential is gone (r3) ----


def test_static_bifrost_is_a_dynamic_owner() -> None:
    """Dropping bifrost from the consumers would give its role a login and a password again."""
    assert "bifrost" in set(_consumers().values())


def test_static_owner_roles_cannot_log_in_and_get_no_password() -> None:
    text = _database_tf()
    pw = _block(text, r'^resource "random_password" "password"')
    assert re.search(
        r"for_each\s*=\s*setsubtract\(toset\(local\.roles\),\s*local\.postgres_dynamic_owners\)", pw
    )
    role = _block(text, r'^resource "postgresql_role" "role"')
    assert re.search(
        r"^\s*login\s*=\s*!contains\(local\.postgres_dynamic_owners,\s*each\.key\)", role, re.M
    )
    assert re.search(
        r"^\s*password\s*=\s*contains\(local\.postgres_dynamic_owners,\s*each\.key\)\s*\?\s*null",
        role,
        re.M,
    )


def test_static_kv_for_bifrost_is_gone() -> None:
    for tf in APPS.glob("*.tf"):
        assert "default/bifrost/db" not in tf.read_text(), (
            f"{tf.name} still writes default/bifrost/db"
        )
    assert "bifrost_db_credentials" not in (APPS / "services.tf").read_text()


# ---- policies and JWT roles (r4) ----


def _infra_machine_roles() -> str:
    return (INFRA / "machine_roles.tf").read_text()


def test_jwt_consumer_lists_match_across_roots() -> None:
    """Applications mints for a job and infrastructure lets it log in: both name the same jobs."""
    infra = re.search(
        r"^\s*postgres_dynamic_consumers\s*=\s*toset\(\[(.*?)\]\)",
        _infra_machine_roles(),
        re.M | re.S,
    )
    assert infra, "the infrastructure root has no local.postgres_dynamic_consumers"
    jobs = set(re.findall(r'"([\w-]+)"', infra.group(1)))
    assert jobs == set(_consumers())


def test_jwt_policy_reads_only_its_own_creds_path() -> None:
    policy = _block(_infra_machine_roles(), r'^resource "vault_policy" "postgres_creds"')
    assert re.search(r"^\s*for_each\s*=\s*local\.postgres_dynamic_consumers", policy, re.M)
    assert re.search(r'^\s*name\s*=\s*"postgres-creds-\$\{each\.key\}"', policy, re.M)
    assert re.findall(r'path\s+"([^"]+)"', policy) == ["postgres/creds/${each.key}"]
    assert re.findall(r"capabilities\s*=\s*(\[[^\]]*\])", policy) == ['["read"]']


def test_jwt_role_is_bound_to_exactly_one_job_and_keeps_nomad_workloads() -> None:
    role = _block(_infra_machine_roles(), r'^resource "vault_jwt_auth_backend_role" "postgres"')
    assert re.search(r"^\s*for_each\s*=\s*local\.postgres_dynamic_consumers", role, re.M)
    assert re.search(r'^\s*backend\s*=\s*"jwt-nomad"', role, re.M)
    assert re.search(r'^\s*role_name\s*=\s*"postgres-\$\{each\.key\}"', role, re.M)
    assert re.search(r'^\s*bound_audiences\s*=\s*\["vault\.io"\]', role, re.M)
    bound = _block(role, r"^\s*bound_claims\s*=")
    assert re.findall(r"(\w+)\s*=\s*(\S+)", bound) == [
        ("nomad_namespace", '"default"'),
        ("nomad_job_id", "each.key"),
    ]
    assert re.search(
        r'^\s*token_policies\s*=\s*\["nomad-workloads",\s*vault_policy\.postgres_creds\[each\.key\]\.name\]',
        role,
        re.M,
    )
    assert re.search(r"^\s*token_period\s*=\s*1800\b", role, re.M)
    assert re.search(r"^\s*token_explicit_max_ttl\s*=\s*0\b", role, re.M)


def test_jwt_role_claim_mappings_mirror_the_shared_role() -> None:
    """The nomad-workloads policy is templated on the alias metadata these produce."""
    text = _infra_machine_roles()
    shared = _block(text, r'^resource "vault_jwt_auth_backend_role" "redis_cache"')
    ours = _block(text, r'^resource "vault_jwt_auth_backend_role" "postgres"')

    def claims(body: str) -> dict[str, str]:
        return dict(re.findall(r'(\w+)\s*=\s*"(\w+)"', _block(body, r"^\s*claim_mappings\s*=")))

    assert claims(ours) == claims(shared)
    assert '"/nomad_job_id"' in ours
    assert re.search(r"user_claim_json_pointer\s*=\s*true", ours)


# ---- the bifrost job (r5) ----


def test_bifrost_logs_in_with_its_postgres_role() -> None:
    jobspec = (APPS / "services" / "bifrost.hcl").read_text()
    vault = _block(jobspec, r"^\s*vault\s*\{")
    assert re.search(r'^\s*role\s*=\s*"\$\{bifrost_vault_role\}"', vault, re.M)
    job = _block((APPS / "services.tf").read_text(), r'^resource "nomad_job" "bifrost"')
    assert re.search(r'^\s*bifrost_vault_role\s*=\s*"postgres-bifrost"', job, re.M)


def test_bifrost_renders_pg_creds_from_the_lease() -> None:
    jobspec = (APPS / "services" / "bifrost.hcl").read_text()
    lease = re.search(
        r'\{\{- with secret "\$\{bifrost_db_secret\}" \}\}\s*'
        r"PG_USER=\{\{ \.Data\.username \}\}\s*PG_PASSWORD=\{\{ \.Data\.password \}\}",
        jobspec,
    )
    assert lease, "PG_USER/PG_PASSWORD do not come from the lease's .Data"
    template = (
        jobspec[: lease.start()].rsplit("template {", 1)[1]
        + jobspec[lease.end() :].split("\n      }\n", 1)[0]
    )
    modes = re.findall(r'^\s*change_mode\s*=\s*"(\w+)"', template, re.M)
    assert modes in ([], ["restart"]), f"the lease's template sets change_mode {modes}"
    job = _block((APPS / "services.tf").read_text(), r'^resource "nomad_job" "bifrost"')
    assert re.search(
        r'^\s*bifrost_db_secret\s*=\s*"\$\{vault_mount\.postgres\.path\}/creds/'
        r'\$\{vault_database_secret_backend_role\.postgres\["bifrost"\]\.name\}"',
        job,
        re.M,
    )


# ---- the developer policy (r6) ----


@pytest.mark.parametrize("path", ["sys/mounts/postgres", "postgres/config/*", "postgres/roles/*"])
def test_developer_grants_the_postgres_mount(path: str) -> None:
    policy = _block((INFRA / "identity.tf").read_text(), r'^resource "vault_policy" "developer"')
    grant = re.search(rf'path "{re.escape(path)}" \{{\s*capabilities = (\[[^\]]*\])', policy)
    assert grant, f"developer has no {path}"
    assert grant.group(1) == '["create", "read", "update", "delete"]'
