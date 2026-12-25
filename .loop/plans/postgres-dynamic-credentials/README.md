---
type: plan
title: 'Plan: postgres-dynamic-credentials'
description: Stand up Vault's Postgres database secrets engine and move Bifrost onto a per-lease Postgres user, the first slice of ADR 0005's rollout.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-19T05:59:15+00:00'
slug: postgres-dynamic-credentials
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# postgres-dynamic-credentials

Relayed from: none

## Intent

Stand up Vault's database secrets engine for Postgres, as
[ADR 0005](/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md)
decided and the S2 spike proved, and move Bifrost onto it. Today every
Postgres consumer reads a static, never-expiring password out of KV, and every
role gets it from `random_password.password` in
`deployments/applications/database.tf`. Bifrost (v2.7.0, config store in
Postgres) reads `default/bifrost/db`, written by
`vault_kv_secret_v2.bifrost_db_credentials` in
`deployments/applications/secrets.tf`, through the `bifrost.env` template in
`deployments/applications/services/bifrost.hcl` (`PG_USER` and
`PG_PASSWORD`). After this ticket Bifrost is the first consumer off that path,
and the shape is in place to take the rest one list entry at a time.

The outcome that shows it worked: Bifrost runs healthy on a user Vault minted
for its lease, with its virtual keys, providers and governance rows intact and
a chat completion through it answering. A lease minted from
`postgres/creds/bifrost` and then revoked leaves
`select count(*) from pg_roles where rolname = '<user>'` at 0 and a fresh login
with its password refused. The old static `bifrost` password is refused (role
`bifrost` is `NOLOGIN`), `secret/default/bifrost/db` no longer exists, and no
object in the `bifrost` database is owned by a minted user.

Scope, mirroring the Redis engine in `deployments/infrastructure/database.tf`:

- A dedicated mount `postgres` (not `database`, which the deleted S2 PoC used),
  one connection authenticating as a dedicated `vault-dbengine-admin` role
  (LOGIN, CREATEROLE, `ADMIN OPTION` on each owner role), never as root
  `localstack`.
- `local.postgres_dynamic_consumers`, one entry per converted job, in each
  root: in applications it maps the job to its owner role and drives one
  `vault_database_secret_backend_role`; in infrastructure it lists the job and
  drives one `vault_policy` and one `vault_jwt_auth_backend_role`, as
  `local.redis_cache_consumers` does. A test keeps the two lists equal.
  An owner role named there keeps its database and objects but becomes
  `NOLOGIN` with no password, and loses its `random_password` and its human
  copy at `default/postgres/<role>`.
- The six points ADR 0005 says must carry forward: `ALTER ROLE "{{name}}" SET
  ROLE "<owner>"` in every `creation_statements`; `change_mode = "restart"` on
  the credential template (Bifrost's `bifrost.env` template sets no
  `change_mode`, so the default restart applies); production TTLs (renewal
  `default_ttl` of 1h, `max_ttl` 720h, the Redis engine's reasoning: a mint is
  a restart); a dedicated JWT role per job per
  [ADR 0006](/decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md)
  whose `token_policies` keep `nomad-workloads` for Bifrost's other KV reads and
  whose `claim_mappings` mirror the shared role; the write-only chain from
  [Terraform write-only credential chains](/practices/terraform-write-only-credentials.md)
  (`ephemeral "random_password"`, `password_wo` on both `postgresql_role` and the
  connection, `disable_read = true` on the admin KV copy, all written in one
  apply); and failure mode 4, settled by spike before build (risk 1).
- One departure from ADR 0005's point 5, which named `roles` on the admin
  role. `cyrilgdn/postgresql` 1.26.0 `resourcePostgreSQLRoleUpdate` runs
  `revokeRoles` then `grantRoles` on every update of a role, whatever changed:
  it revokes every membership the role holds and grants back only `roles`,
  without `ADMIN OPTION`. Its read lists every role the admin is a member of,
  and from PostgreSQL 16 the creator of a role is made a member of it with
  `ADMIN OPTION`, so each live minted user shows up as drift in `roles`.
  At a 720h `max_ttl` a lease is always live, so an update would strip the
  admin's hold on live users (and Vault could no longer drop them) and its
  `ADMIN OPTION` on `bifrost`. So the admin role names no `roles` and carries
  `lifecycle { ignore_changes = [roles] }`, each owner membership comes from a
  `postgresql_grant_role` with `with_admin_option = true`, and the code says
  the admin role must not be changed in place while a lease is live: its
  password is rotated through Vault, not by bumping the write-only version.
  This changes ADR 0005's accepted requirement 5, so the draft record O5 writes
  carries it as a requirement, and ADR 0005 gets a dated line under
  `## Corrections` pointing to that record, so the next conversion does not
  follow the old text back to the failure.
- An owner role that goes `NOLOGIN` keeps its old password hash: the same
  provider's `setRolePassword` does nothing when `password` becomes empty.
  `NOLOGIN` alone refuses the old password, and rollout step 5 clears the hash
  with `ALTER ROLE bifrost PASSWORD NULL` so a later `LOGIN` cannot revive it.

Placement follows `.claude/rules/terraform-file-layout.md` and keeps the
exception to the root boundary as small as the write-only chain allows. The
admin role must be created by the `postgresql` provider, which only the
applications root has (`provider "postgresql"` in
`deployments/applications/providers.tf`), and the chain must write that role,
its KV copy and the Vault connection in one apply. So the applications root
holds the engine: mount, connection, admin role and Vault database roles in
`database.tf` (the roles name the connection, which must exist first), and the
admin KV copy in `secrets.tf`. The per-job `vault_policy` and
`vault_jwt_auth_backend_role` are not tied to the chain, so they stay where
every other per-job policy and JWT role lives, in
`deployments/infrastructure/machine_roles.tf`, beside the Redis engine's
`redis_cache_read` and `redis_cache`, which already serve an application job
(ADR 0006's 2026-10-19 Correction). The job stays in `services.tf`.

The engine half still breaks the boundary in
`.okf/architecture/deployment-layers.md` ("Applications root ... any Vault
mount, auth method, policy or role" in its does-not-own column). The operator
chose an applications-root engine on 2026-11-19, in a plan they committed
themselves (commit `bf52c9663`, "operator: commit plans"), over keeping every
Vault object in infrastructure, which would split the write-only chain across
two roots so the connection could not verify on a first apply and every
rotation would need both roots in order. Their choice then also put the
policies and JWT roles in applications; this plan narrows it to the objects the
chain forces, so the exception covers no more than they chose and the rest
follows the documented boundary. O5 writes the placement down as a draft
decision record for the operator to accept. The `developer` policy in
`deployments/infrastructure/identity.tf` gains exact grants on
`sys/mounts/postgres`, `postgres/config/*` and `postgres/roles/*`, so
infrastructure applies first, as it already does.

Rollout, so Bifrost is down for no more than one restart:

1. Back up the `bifrost` database with `pg_dump -Fc` to a scratch directory
   outside the repo.
2. Destroy the stale KV metadata at `secret/default/postgres/vault-dbengine-admin`
   (spike:postgres-dynamic-credentials/2).
3. Apply infrastructure from one saved, targeted plan: `vault_policy.developer`
   (O1) and the bifrost policy and JWT role (O3).
4. Apply applications from one saved, targeted plan: the engine, admin role,
   Vault database roles, the job, and the `bifrost` role going
   `NOLOGIN` with its KV entries gone (O2 to O4). Bifrost restarts once, as the
   job update replaces its alloc. The job depends on the database role by
   reference, so it registers only once Vault can mint. The `bifrost` role
   goes `NOLOGIN` a little before the job update; the old alloc keeps the
   sessions it holds, as spike 4 saw after a revoke, so this adds no restart.
5. As root, `ALTER ROLE bifrost PASSWORD NULL`.

Rollback, if Bifrost does not come up healthy on the minted user: as root, give
role `bifrost` `LOGIN` and a fresh password, write it to
`secret/default/bifrost/db` with `vault kv put`, and `nomad job revert bifrost`
to the version before the cutover, whose template reads that path under the
default `nomad-workloads` role. That is one more restart and touches no data;
the database is only ever owned by `bifrost`. The `pg_dump` from step 1 covers
data loss, which risk 1's spike rules out. Only once the reverted job runs on
the static user, `git revert` of the ticket commit and an apply of both roots
put Terraform back in step; that writes a new static password and costs one
more restart, and destroys the `postgres` mount.

Postgres consumers today, and what this ticket does with each:

| Consumer | Credential | Anchors | Here |
|---|---|---|---|
| bifrost job | role `bifrost`, KV `default/bifrost/db` | `nomad_job.bifrost` in `deployments/applications/services.tf` (`bifrost_db_secret`), `deployments/applications/services/bifrost.hcl` (`bifrost.env` template), `deployments/applications/services/bifrost/config.json` (`config_store`), `vault_kv_secret_v2.bifrost_db_credentials` in `deployments/applications/secrets.tf` | converted |
| openviking job | role `openviking`, KV `default/openviking/db`, read by two templates | `nomad_job.openviking` in `deployments/applications/services.tf`, `deployments/applications/services/openviking.hcl`, `deployments/applications/services/openviking/ov.conf.json`, `vault_kv_secret_v2.openviking_db_credentials` | follow-up |
| openfga job | role `openfga`, KV `default/openfga/postgres` | `deployments/applications/services/openfga.hcl`, `vault_kv_secret_v2.openfga_db_credentials` | follow-up |
| dex job | role `dex`, KV `default/dex/postgres` | `deployments/applications/services/dex.hcl`, `vault_kv_secret_v2.dex_db_credentials` | follow-up |
| otel-postgres job | role `otel_postgres` (`pg_monitor`, owns no database), KV `default/otel-postgres/db` | `deployments/applications/services/otel-postgres.hcl`, `vault_kv_secret_v2.otel_postgres_db_credentials` | follow-up |
| phoenix (job retired, role and database kept for traces) | role `phoenix`, KV `default/phoenix/postgres` | `vault_kv_secret_v2.phoenix_db_credentials` | follow-up decision: no job to convert |
| ducklake_owner, ducklake_reader | static roles, no job | `local.roles` and `postgresql_grant.reader` in `deployments/applications/database.tf` | follow-up decision |
| human copies | KV `default/postgres/<role>` | `vault_kv_secret_v2.postgres_credentials` in `deployments/applications/secrets.tf` | `bifrost` entry removed here, rest untouched |
| postgres-exporter sidecar | root `localstack` | `deployments/infrastructure/services/postgres.hcl` (`DATA_SOURCE_NAME`) | follow-up (old R8) |
| backup-postgres `pg_dumpall` | root, KV `default/backup-postgres/postgres` | `deployments/infrastructure/services/backup-postgres.hcl`, `deployments/infrastructure/secrets.tf` | follow-up (old R8) |
| applications root `postgresql` provider | root, ephemeral read of `default/postgres/localstack` | `deployments/applications/providers.tf`, `ephemeral "vault_kv_secret_v2" "postgres_admin"` in `deployments/applications/services.tf` | follow-up (old R8) |
| Postgres server bootstrap | root, set once at first start | `deployments/infrastructure/services/postgres.hcl` (`POSTGRES_USER`), `deployments/infrastructure/secrets.tf` | untouched |

Memex was removed (ADR 0036) and MLflow no longer runs, so neither is a
consumer. Grafana is gone.

Spike:postgres-dynamic-credentials/2 found the S2 PoC's KV entry
`secret/default/postgres/vault-dbengine-admin` still live (version 1, an old
admin password for a role that no longer exists). O2's admin KV copy writes
over that path, and rollout step 2 destroys the stale versions first so no old
password survives.

Out of scope: humans getting credentials from the engine (old S1), rotating the
root password, and the consumers marked follow-up above.

## Problems

- P1: Bifrost logs in to Postgres with a static Terraform-generated password that never expires, so a leaked copy works until someone changes it by hand
- P2: No Vault database secrets engine for Postgres exists, so no job can get a short-lived Postgres user

## Goals

- G1: Bifrost's Postgres credential dies with its lease, and a revoked lease's user can no longer connect
- G2: Converting the next Postgres consumer is one entry in each root's consumer list plus its jobspec change

## Outcomes

### O1: The `developer` policy grants the `postgres` mount and its config and roles paths
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/identity.tf`
- checked by: an infrastructure apply, then `vault policy read developer` holds `sys/mounts/postgres`, `postgres/config/*` and `postgres/roles/*`
- seen by: operator

### O2: A `postgres` database engine mints users as `vault-dbengine-admin`, one role per entry in `local.postgres_dynamic_consumers`
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/database.tf`, `deployments/applications/secrets.tf`
- checked by: `vault read postgres/config/postgres` shows username `vault-dbengine-admin`; `terraform state pull` holds zero copies of the admin password; `vault read postgres/creds/bifrost` mints a user whose `current_user` is `bifrost`
- seen by: operator

### O3: Each converted job gets its own Vault policy and JWT role reading only its `postgres/creds/<job>` path
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/infrastructure/machine_roles.tf`
- checked by: `vault read auth/jwt-nomad/role/postgres-bifrost` shows `bound_claims` on `nomad_job_id = bifrost` and both `nomad-workloads` and the creds-read policy, whose only path is `postgres/creds/bifrost`; a test fails when the two roots' consumer lists differ
- seen by: operator

### O4: Bifrost reads a minted Postgres user and its static password is gone
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2, O3
- touches: `deployments/applications/services.tf`, `deployments/applications/services/bifrost.hcl`, `deployments/applications/secrets.tf`, `deployments/applications/database.tf`
- checked by: on the live cluster, Bifrost's alloc is healthy on a `v-*` user, its virtual key and provider counts match the pre-cutover dump, and a chat completion through it answers; a revoked `postgres/creds/bifrost` lease leaves 0 rows in `pg_roles` for its user and a fresh login refused; the old `bifrost` password is refused; `vault kv get secret/default/bifrost/db` is not found; `select count(*) from pg_class c join pg_roles r on r.oid = c.relowner where r.rolname like 'v-%'` in the bifrost database is 0
- seen by: operator

### O5: The knowledge bundle and docs say the engine is built and where it lives
- kind: support
- goal: G2
- fixes: P2
- needs: O4
- touches: `.okf/components/postgres.md`, `.okf/components/bifrost.md`, `.okf/components/vault-secrets-engines.md`, `.okf/proposals/postgres-dynamic-credentials.md`, `.okf/architecture/deployment-layers.md`, `.okf/components/terraform-roots.md`, `docs/explanation/workload-identity.md`, `.okf/summary.md`, `.okf/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md`, `new:.okf/decisions/0060-the-postgres-database-engine-lives-in-the-applications-root.md`
- checked by: `kmctl check` passes; `deployment-layers.md` names the applications-root engine as a known exception in its owns table and Depicts section; the draft record states the admin-role membership requirement and ADR 0005's Corrections points to it
- seen by: nobody

## Could invalidate this plan

- Risk 1 (spike): ADR 0005's untested failure mode 4, on Bifrost 2.7.0. If a
  minted user with `ALTER ROLE ... SET ROLE "bifrost"` cannot start Bifrost
  2.7.0 against the tables `bifrost` already owns (its startup migrations, its
  config.json merge into the store), or Bifrost's driver resets the role
  (`RESET ROLE`, `DISCARD ALL`) so new objects land on the minted user and
  revocation fails, Path A does not fit this consumer. The same run shows
  whether the store's state survives the switch: virtual keys, providers made
  in the UI, and governance rows must read back unchanged.
  Settled: spike:postgres-dynamic-credentials/4 ran Bifrost 2.7.0 on users a
  scratch Vault engine minted with these exact creation statements, against a
  `NOLOGIN` owner role. On an empty database its 334 migrations left 577
  objects owned by the owner and 0 by `v-*`. On a copy restored from a dump of
  the live store it came up healthy with the virtual key, provider, key,
  provider-config, routing-rule and migration counts and hashes unchanged, and
  its API listed 9 virtual keys and 5 providers. `RESET ROLE`, `DISCARD ALL`
  and `RESET ALL` all leave `current_user` on the owner; only `SET ROLE NONE`
  does not. Revoking the lease while Bifrost held 5 sessions dropped the user
  and refused a fresh login, and the held sessions kept working. Limits: local
  docker, not the Nomad job, and a scratch owner role; the live cutover checks
  the rest.
- Risk 2 (spike): the write-only chain the S2 PoC used (`ephemeral
  "random_password"`, `password_wo` on `postgresql_role` at
  `cyrilgdn/postgresql ~>1.26.0`, `password_wo` on the connection and
  `data_json_wo` with `disable_read` at `hashicorp/vault ~>5.3.0`) must still
  validate and apply from a `localstack login` session, and the PoC's leftovers
  (the `database/` mount, `vault-dbengine-admin` role, its KV entry, any
  `database-secrets-poc` address in applications state) must not collide. If
  the chain no longer works, the admin password lands in Consul-backed state
  and the practice's exception for keeping the engine in Terraform collapses.
  Settled: spike:postgres-dynamic-credentials/3 applied the whole chain in one
  apply on vault 5.3.0, postgresql 1.26.0 and random 3.9.0 from a
  `localstack login` session, with 0 copies of the password in state and a
  clean second plan. spike:postgres-dynamic-credentials/2 found no colliding
  mount, role or state address, and one stale KV entry rollout step 2 removes.
  Not covered there: the Consul backend and `ADMIN OPTION` grants, which risk
  1's spike and the build check.
