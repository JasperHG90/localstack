---
type: component
title: Postgres
description: "One PostgreSQL 18 server with pgvector on firebat, split across both Terraform roots: the infrastructure root runs the job, its exporter sidecar and the root credential, and the applications root creates every database and role through that root credential. Bifrost logs in as a user Vault mints per lease, every other login is still a static password, and the golang-migrate folder is a scaffold nothing runs."
tags: [postgres, pgvector, database, vault, terraform, component]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-09-27
sources:
  - id: postgres-jobspec
    resource: deployments/infrastructure/services/postgres.hcl
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: app-database
    resource: deployments/applications/database.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-providers
    resource: deployments/applications/providers.tf
  - id: migrations
    resource: applications/migrations/justfile
---

# Postgres

One server holds every relational database on the cluster. It is built in two
Terraform roots, and the second cannot plan until the first has applied.

## The pieces

| Piece | Where |
| --- | --- |
| Job `postgres`, pinned to firebat, image `docker.io/pgvector/pgvector:pg18-trixie` | `deployments/infrastructure/services/postgres.hcl` |
| Host volume `postgres` (10 to 100 GiB, firebat) | `nomad_dynamic_host_volume.postgres` in `deployments/infrastructure/services.tf` |
| Firewall: 5432 from `192.168.0.0/16`, 9187 from Prometheus (.47) only | `local.firewall_rules` in the same file |
| Root login `localstack`, password `random_password.postgres_root` | KV `default/postgres/localstack`, `deployments/infrastructure/secrets.tf` |
| Exporter sidecar `postgres-exporter`, v0.20.1, port 9187 | second task in `postgres.hcl` |
| Roles, databases, extensions, reader grants | `deployments/applications/database.tf` |
| Per-consumer password copies | `deployments/applications/secrets.tf` |
| Vault database engine `postgres/`, admin role `vault-dbengine-admin`, one Vault role per job | `deployments/applications/database.tf` |
| Per-job creds policy and JWT role `postgres-<job>` | `deployments/infrastructure/machine_roles.tf` |

The server registers in Consul as `postgres-db`. The applications root finds
it that way: `data.consul_service.postgres` supplies the host for the
`postgresql` provider, and `ephemeral.vault_kv_secret_v2.postgres_admin`
supplies the root login (`deployments/applications/services.tf`,
`deployments/applications/providers.tf`). So the apply order is fixed:
infrastructure first, until the job is running and registered, then
applications.

## What the applications root creates

`local.roles` and `local.databases` in `deployments/applications/database.tf`
drive everything. Each role gets a `random_password`, a `postgresql_role` with
login, and a KV entry at `default/postgres/<role>`, except an owner role in
`local.postgres_dynamic_owners`, which is `NOLOGIN` with no password (below).
Each database gets an owner,
`lc_collate = "C"`, and its listed extensions. Today's set:

- `ducklake`, owned by `ducklake_owner`, with `ducklake_reader` granted
  `SELECT` on tables in `public`.
- `openviking`, with the `vector` extension. It has its own history, in
  [The OpenViking database](/components/openviking-database.md).
- `phoenix`, kept after the phoenix job was retired so the stored traces
  survive. Its KV entry stays for the same reason.
- `bifrost`, which Bifrost migrates itself for its config store. Its owner
  role `bifrost` cannot log in, and Bifrost logs in as a leased user.

One role has no database: `otel_postgres`, the OpenTelemetry Collector's
login for OpenObserve's Databases page, is granted `pg_monitor` by
`postgresql_grant_role.otel_postgres_monitor` and nothing else, so it reads
`pg_stat_activity` and the statistics views and writes nothing.

A job cannot read `default/postgres/<role>`. The `nomad-workloads` Vault
policy only grants a job `secret/data/<namespace>/<job_id>/*`
(`bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2`), so
every static consumer gets a second copy of its password under its own prefix:
`default/openviking/db`, `default/otel-postgres/db`,
`default/openfga/postgres` and `default/dex/postgres` for running jobs, and
`default/phoenix/postgres` kept for a retired one. The `default/postgres/*`
entries are for people.

## Bifrost logs in as a leased user

Vault's database engine at `postgres/` mints Bifrost a Postgres user per
lease ([ADR 0005](/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md),
built on 2026-12-12). Vault logs in as `vault-dbengine-admin`, a `CREATEROLE`
login holding admin option on each owner role, whose password went in
write-only, so no state holds it. A copy for people is at
`default/postgres/vault-dbengine-admin`. Each minted user is created `IN ROLE`
its owner and runs `SET ROLE` to it on login, so every object it makes
belongs to the owner and revoking the lease can drop it. Renewal is hourly and
a new user, which restarts the job, comes at the 720h `max_ttl`.

The engine is in the applications root and the job's policy and JWT role in
infrastructure ([ADR 0060](/decisions/0060-the-postgres-database-engine-lives-in-the-applications-root.md)).
To move another job, add it to `local.postgres_dynamic_consumers` in both
roots, apply infrastructure, then switch its jobspec to
`vault { role = "postgres-<job>" }` and `postgres/creds/<job>`.

**Do not change `vault-dbengine-admin` in place.** The provider revokes every
membership on any update, which strips the admin's hold on live users, so
Vault could no longer drop them. Rotate its password with
`vault write -f postgres/rotate-root/postgres`.

**Rolling Bifrost back to a static password** takes one restart and touches
no data, since `bifrost` owns everything in the database:

1. As root, `ALTER ROLE bifrost LOGIN PASSWORD '<new>'`.
2. `vault kv put -mount=secret default/bifrost/db username=bifrost password=<new>`.
3. `nomad job revert bifrost 26`, the last version before the cutover, whose
   template reads that path under the default `nomad-workloads` role.
4. Only once that runs, revert the change in git and apply both roots.

Nomad keeps only the last six job versions. Once 26 is gone, skip steps 1
to 3: on a branch from current main, `git revert -m 1` the ticket's merge
commit and apply `-target=nomad_job.bifrost`. That sets a fresh password on
the role and in `default/bifrost/db` and registers the current jobspec on the
static path, so no newer Bifrost change is lost. Then apply both roots.

## Three consumers log in as root

The exporter sidecar (its `DATA_SOURCE_NAME` template), the nightly
`backup-postgres` job (through its own copy at
`default/backup-postgres/postgres`), and the applications root's `postgresql`
provider all authenticate as `localstack`. R8 (a stub ticket) owns moving them
off. Until it does, the root password cannot rotate without breaking all
three at once, which is why S2 built a separate admin role for Vault instead
of handing Vault this one.

## Invariants and what enforces them

- **The root password is set once, at first start.** The image applies
  `POSTGRES_USER` and `POSTGRES_PASSWORD` only when `PGDATA` is empty. Replacing
  `random_password.postgres_root` rewrites both KV copies but leaves the
  server's real password alone, and every root consumer then fails to log in.
  Nothing checks this.
- **The `vector` extension depends on the image.** `postgresql_extension`
  creates it in `openviking`, and only the pgvector image ships
  the library. Moving to a stock postgres image breaks every vector column.
- **Reader grants cover the tables that exist at apply time.**
  `postgresql_grant.reader` grants `SELECT` on existing tables in `public`
  and sets no default privileges, so a table created later is not readable by
  `ducklake_reader` until the next apply.

## Traps

- **Exporter versions.** v0.16.0 could not read PostgreSQL 17 or later and
  logged the same error 3454 times in one allocation. v0.20.1 fixes it, but
  only with `--collector.stat_checkpointer`, which ships off. The counter
  names changed too. The `###` block in `postgres.hcl` has the detail. Check
  the dashboards before the next bump.
- **The exporter is scraped twice.** Prometheus has a static `postgres` job
  on `192.168.2.30:9187`, and the sidecar's Consul service carries the
  `prometheus` tag, so the `consul_services` job scrapes it again under
  `job="postgres-exporter"`. `PostgresScrapeDown` reads
  `up{job="postgres"}`, the static job only. `PostgresDown` reads `pg_up` with
  no job selector, so it sees both scrapes and fires two series. Dropping the
  static job leaves `PostgresScrapeDown` with no data.
- **firebat is full.** Postgres reserves 2200 MHz between its two tasks, and
  with HAProxy the node is committed to about 3100 MHz. That is why the
  registry and both backup jobs run elsewhere.
- **Role memberships.** `postgresql_role` strips memberships granted by
  `postgresql_grant_role` on the next apply, unless its `roles` names them
  too. `local.role_memberships` in `database.tf` does that for
  `otel_postgres`, so add any new grant there as well. The engine's admin is
  the opposite case: it names no `roles` and ignores them (see above). See
  [Terraform write-only credential chains](/practices/terraform-write-only-credentials.md).
- **Backups need no change per database.** `pg_dumpall` copies every
  database, which is how `openviking` got covered without an edit
  (`be88f27e`). See
  [GCS backups](/components/gcs-backups.md).

## Where the other credentials are heading

[ADR 0005](/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md)
chose Vault's database secrets engine over PostgreSQL 18 OAuth, and
[ADR 0006](/decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md)
gives each converted job its own JWT role. Bifrost is the only job converted
so far. Openviking, openfga, dex and otel-postgres still read static
passwords, and no ticket in the current loop moves the three root consumers
(the old R8). The spike's findings are in
[Short-lived Postgres credentials from Vault](/proposals/postgres-dynamic-credentials.md).
The spike's Terraform, `database-secrets-poc.tf`, was deleted from the
applications root in 19c1696. Any applications apply since then plans to
destroy whatever of it that state still tracked, so do not assume the
`database/` mount it describes is still live.

## The migrations folder

`applications/migrations/` holds a golang-migrate scaffold from 8abced4 that
nothing wires in. Its `justfile` points `migrate` at `./migrations` while the
files are in `db/migrations`, and aliases a `setup` recipe that does not exist.
The one migration creates a role `ducklake` with an empty password, which
Terraform does not declare, and its down file drops a `users` table instead.
Services own their schema (Bifrost migrates its own) and Terraform owns roles.
Treat the folder as dead until someone decides otherwise.

## Evidence

Built or recorded from these, which a `sources` entry cannot point at:

- loop ticket `S2-spike-postgres-vault-creds` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- loop ticket `R8-rollout-postgres-root-consumers` (its plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
- commit `be88f27e`, which moved the daily bucket backup to `openviking` (its ticket's plan and any verdicts are under `.loop/` at commit `48f52e2`, from before the `5b2ed1b` loop reset)
