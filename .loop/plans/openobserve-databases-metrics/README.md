---
type: plan
title: 'Plan: openobserve-databases-metrics'
description: Fill the Metrics tab of OpenObserve's Infra > Databases page for firebat's Postgres, with an OpenTelemetry Collector postgresql receiver that feeds _o2_dbm_server and a database identity that matches the host metrics' host name.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:31:21+00:00'
slug: openobserve-databases-metrics
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-databases-metrics

Relayed from: none

## Intent

On Infra > Databases, filtered to Database=192.168.2.30, Engine=postgresql,
Schema=openviking, Top queries (17) and Slowest calls (762) fill from the
psycopg CLIENT spans that openobserve-databases-view added. The Metrics tab is
empty, for two separate reasons:

1. **Database load** reads `_o2_dbm_server`, which only a database receiver
   creates. Traces cannot fill it. OpenObserve v1.2.0 reports
   `server_queries_capture: off` and `server_samples_capture: off` on
   `/db_monitoring/server_queries` and `/server_samples`, which read
   `_o2_dbm_server` and `dbm_server_logs` (spike:openobserve-infra-views/2).
   Nothing sends server-side Postgres data to OpenObserve today: the
   `postgres-exporter` sidecar in
   `deployments/infrastructure/services/postgres.hcl` feeds Prometheus `pg_*`
   names, which the page does not read.
2. **Host panels** (CPU, memory, network) match by host name. The instance is
   named by the spans' server address, `192.168.2.30`, because OpenViking's
   DSN uses the Consul node address (`postgres_host` in
   `deployments/applications/services.tf`). The host metrics carry
   `host.name=firebat`, the Nomad node name the resource processor in
   `deployments/infrastructure/services/otel-hostmetrics.hcl` sets. The two
   never meet.

What this ticket does:

1. **A monitoring login.** `deployments/applications/database.tf` gains a
   login role `otel_postgres` with membership in `pg_monitor` and no
   database of its own. Its password comes from the same
   `random_password.password` set as every other role, and
   `deployments/applications/secrets.tf` writes it to KV
   `default/otel-postgres/db`, the shape of `default/bifrost/db`. ADR 0005
   says Postgres credentials come from Vault's database engine, but that
   engine is not built yet (postgres-dynamic-credentials is in planning), so
   this role is static like the other six and becomes one more entry in that
   rollout.
2. **A collector job with the postgresql receiver.** Alloy v1.19.2 has no
   `otelcol.receiver.postgresql` at any stability level, and its `alloy otel`
   engine has none either (spike:openobserve-infra-views/1), so the receiver
   runs in the OpenTelemetry Collector contrib image already pinned for
   `otel-hostmetrics` (0.166.0, multi-arch digest,
   spike:openobserve-infra-views/7). A new service job, count 1, in the
   applications root, beside the role and the token mint:
   `new:deployments/applications/services/otel-postgres.hcl`, registered in
   `deployments/applications/services.tf`. Its collector config is a native
   YAML file, `new:deployments/applications/services/otel-postgres/config.yaml`,
   loaded from disk (the convention of ADR 0042 and ADR 0046), with the
   password and token read from env the Nomad template renders into
   `secrets/`, so the YAML holds no secret. The receiver points at
   `192.168.2.30:5432` (the firewall already admits 192.168.0.0/16 on 5432)
   and enables only the metrics and events the Metrics tab reads, as ADR 0048
   asks. Spike R1 (spike:openobserve-databases-metrics/2) names them:
   `query_sample_collection` with the `db.server.query_sample` event, the
   default `postgresql.backends` and `postgresql.connection.max`, and the
   optional `postgresql.blks_hit`, `postgresql.blks_read` and
   `postgresql.deadlocks`. `db.server.top_query` stays off, because without
   `pg_stat_statements` it logs an error every 15 s. Logs go to
   `/api/default/v1/logs` with header `stream-name: _o2_dbm_server`, and
   metrics to the normal OTLP metrics path. OpenObserve needs no setting.
   The instance is the resource `server.address`, which the receiver takes
   from its endpoint host, so a `resource` processor sets
   `server.address=firebat` and `service.instance.id=firebat:5432`. That
   keeps the receiver and the renamed spans on one instance with no DNS
   dependency. The receiver's `collection_interval` is `60s`, not the 10 s
   default: spike:openobserve-databases-metrics/3 measured OpenObserve at a
   1444 MiB peak with 10 s polls, under the 1536 MiB hard limit but over the
   1380 MiB bar, and the operator accepted R4 on the condition that the
   interval goes to 60 s and the after-apply check records memory.
   The job copies the shape of `otel-hostmetrics`: hard `memory = 128`,
   `GOMEMLIMIT=100MiB`, `memory_limiter` first (ADR 0049), and an ingest-only
   token copied into `default/otel-postgres/openobserve` by a `terraform_data`
   that runs `scripts/openobserve_mint_ingest_token.sh` with token name
   `alloy`, as `terraform_data.openobserve_otel_hostmetrics_token` does
   (ADR 0044). ADR 0044 has the root that runs the consumer write the KV
   path once with a non-empty placeholder, `ignore_changes = [data_json]`
   and `disable_read = true`, because the mint script's `vault kv patch`
   fails on a path that does not exist. The consumer here is in the
   applications root, so `deployments/applications/secrets.tf` writes that
   placeholder, and the token copy and the job depend on it. firebat's CPU is fully reserved (`.okf/nodes/firebat.md`), so
   the job runs elsewhere; right before the apply the builder reruns the
   unallocated-memory query of spike:openobserve-infra-views/10 and places it
   on a node with at least 128 MB free.
3. **One name for the instance.** The host panels need the database instance
   and the host to share a name. The planned fix is in Alloy's
   `otelcol.processor.transform.openobserve` in
   `deployments/infrastructure/services/alloy.hcl`: on CLIENT spans with
   `db.system`, set `net.peer.name` from `192.168.2.30` to `firebat`, and
   `server.address` the same way only where it is present (psycopg 0.61b0
   spans carry `net.peer.name` and no `server.address`,
   spike:openobserve-databases-metrics/1), on the OpenObserve leg only (Tempo
   keeps the raw span). The receiver's resource then carries the same
   instance name. After this the operator filters on Database=firebat; rows
   rolled up under `192.168.2.30` stay until retention drops them.
4. **Knowledge.** `.okf/components/openobserve.md` (the Databases page
   section) replaces "the instances view stays empty" with what fills the
   Metrics tab and the rename. `.okf/components/postgres.md` lists the
   `otel_postgres` role. A third collector job sits outside ADR 0049's "other
   host signals SHOULD go to this collector", so the builder writes a draft
   decision record (kmctl `new`, kind `decision`): database metrics come from
   one single-instance contrib collector job, rejecting a firebat-only
   receiver inside `otel-hostmetrics`.

A test, `new:cli/tests/test_openobserve_db_metrics.py`, pins the role's
`pg_monitor` membership and KV path, the job's memory shape and image digest,
the config file loaded from disk with no secret in it, the enabled metric set,
and the Alloy rename statement.

No client data: query samples and top queries carry normalized statements,
which hold table and column names. Spike output and this plan use invented
names only, and the builder greps the staged diff before committing.

The outcome that shows it worked: after both applies and one rollup interval,
Infra > Databases filtered to Database=firebat, Engine=postgresql shows a
non-empty Database load chart on the Metrics tab, the CPU, memory and network
panels show firebat's host metrics, and Top queries still lists OpenViking's
statements.

## Problems

- P1: Nothing sends server-side Postgres samples to OpenObserve, so `_o2_dbm_server` never exists and the Database load chart is empty
- P2: The database instance is named `192.168.2.30` by the spans while host metrics carry `host.name=firebat`, so the host panels match no host
- P3: No read-only Postgres login exists for a collector; the only exporter connects as the superuser

## Goals

- G1: The operator sees firebat's Postgres load on the Metrics tab of Infra > Databases
- G2: The operator sees firebat's CPU, memory and network next to its database on that tab

## Outcomes

### O1: A `pg_monitor` login role with its password in a KV path the collector job can read
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `.okf/components/postgres.md`
- checked by: a test that `otel_postgres` is a login role granted `pg_monitor` and its credential is written to `default/otel-postgres/db`; after the apply, `select pg_has_role('otel_postgres', 'pg_monitor', 'member')` is true and the role cannot write to any openviking table
- seen by: nobody

### O2: A single collector job runs the postgresql receiver against firebat and fills `_o2_dbm_server` and the Database load chart
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services.tf`, `new:deployments/applications/services/otel-postgres.hcl`, `new:deployments/applications/services/otel-postgres/config.yaml`, `deployments/applications/secrets.tf`, `new:cli/tests/test_openobserve_db_metrics.py`, `.okf/components/openobserve.md`, `.okf/decisions/`
- checked by: a test that the jobspec pins the contrib digest, sets `memory = 128`, `GOMEMLIMIT` and `memory_limiter` first, loads the config with `file()` and finds no secret in it, and enables only the metric set spike R1 names; after the apply, OpenObserve holds `_o2_dbm_server`, `/db_monitoring/activity?instance=firebat` returns rows, the Database load chart and the Connections, Cache hit ratio and Deadlocks panels are non-empty, the count of new streams is recorded against ADR 0048, and OpenObserve's memory peak over the first day is recorded with no OOM restart
- seen by: operator

### O3: Database spans name the instance `firebat` on the OpenObserve leg, by rewriting `net.peer.name`, so the host panels match firebat's host metrics
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `new:cli/tests/test_openobserve_db_metrics.py`, `.okf/components/openobserve.md`
- checked by: a test that the OpenObserve transform rewrites `net.peer.name` from `192.168.2.30` to `firebat` (and `server.address` only where present) only on CLIENT spans with `db.system`, and that the Tempo leg is untouched; after the apply, Infra > Databases lists the instance as `firebat`, its CPU, memory and network panels show data, and Top queries still lists OpenViking's statements
- seen by: operator

## Could invalidate this plan

- R1: The contrib postgresql receiver does not create `_o2_dbm_server`: OpenObserve v1.2.0 may want another receiver or ingest path, specific event names (`db.server.query_sample`, `db.server.top_query`), resource attributes, a stream name, or an OpenObserve setting to turn `server_samples_capture` on, and the Metrics tab may read metric names this plan has not listed. Does not hold (spike:openobserve-databases-metrics/2): with no OpenObserve setting, contrib 0.166.0 query samples sent as logs to stream `_o2_dbm_server` became `o2_dbm_kind=activity` rows keyed by `o2_dbm_instance` (resource `server.address`) and filled Database load with 21 points; the `postgresql_*` panels match `service_instance_id=~"<instance>(:port)?"` and filled once the three optional metrics were on. `/server_samples` stays off: it reads statement-duration logs, not this receiver, and is not a Metrics tab panel.
- R2: Renaming the instance does not join the host panels: they may compare a field other than the spans' server address (for example `service.instance.id` with a port, or `host.ip`), or the rename may split Top queries and Slowest calls across two instances. Does not hold (spike:openobserve-databases-metrics/1): v1.2.0 scopes every host panel with `host_name=~"<db_instance>(\..*)?"`, and `db_instance` comes from the span's `net.peer.name` with any port removed. Spans with `net.peer.name=firebat` filled CPU, memory, network and disk for `host_name=firebat` only, and Top queries (4 fingerprints, 12 calls) and Slowest calls (12) stayed whole under `firebat`. psycopg 0.61b0 spans carry no `server.address`, so the rename has to rewrite `net.peer.name`.
- R3: Database load needs top-query data, which the receiver reads from `pg_stat_statements`. That extension is not installed and needs `shared_preload_libraries`, which restarts the single Postgres every service on firebat uses. Then this plan grows a Postgres change and a restart window the operator must schedule. Waiting on a spike (the R1 spike can answer whether query samples from `pg_stat_activity` alone fill the chart). Does not hold (spike:openobserve-databases-metrics/2): a Postgres 18 without the extension filled Database load and Activity from `pg_stat_activity` samples alone. `pg_stat_statements` feeds only server-side Top queries, which this ticket leaves out, so there is no Postgres change and no restart.
- R4: The receiver's metrics and sample events, plus the server rollup, push OpenObserve past its 1536 MiB limit. The worst case measured so far peaked at 1361 MiB against a 1380 bar (spike:openobserve-databases-view/4). Waiting on a spike.
