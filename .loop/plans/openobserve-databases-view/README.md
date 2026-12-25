---
type: plan
title: 'Plan: openobserve-databases-view'
description: Fill OpenObserve's Infra > Databases page by turning on OpenTelemetry psycopg instrumentation in the derived OpenViking image, so its Postgres statements reach OpenObserve as database client spans through the Alloy pipeline it already uses.
generated: {by: 'process:loopctl/3.1.1', at: '2026-12-10T08:05:59+00:00'}
slug: openobserve-databases-view
depends_on: [openobserve-logs]
schema_version: '2.0'
---

# openobserve-databases-view

Relayed from: none

## Intent

OpenObserve Enterprise v1.2.0's Infra > Databases page is empty. Its own
self-check, as the operator saw it, passes "Database monitoring is switched
on" and admin access, and fails "None of your traces mention a database".
So `ZO_DB_MONITORING_ENABLED` is already on (the jobspec does not set it, so
v1.2.0 defaults it on), and the one gap is database client spans. The
`postgresql_*` metrics only decorate rows that spans create
(spike:openobserve-infra-views/2), so this plan adds no metrics.

What makes a row, read from OpenObserve's v1.2.0 source (the enrich corpus
under src/core/src/db_monitoring/corpus and the `/db_monitoring/databases`
handler): a span is stamped with `o2_db_*` columns only when its kind is
CLIENT and the span itself (not its resource) carries `db.system` or
`db.system.name`. SERVER and INTERNAL spans with the same attributes are
refused. `db.statement` or `db.query.text` gives the normalized query row,
`db.name` or `db.namespace` the namespace, and `net.peer.name` or
`server.address` the instance. A rollup job folds stamped spans into
`_o2_db_stats` every 900 s (`ZO_DB_MONITORING_ROLLUP_INTERVAL_SECS`), and the
page reads the rollup plus a live tail of raw spans.

Which cluster service can send such spans, read from each one's source at
its deployed version:

- **OpenFGA v1.23.0** traces its Postgres datastore, but its spans
  (`postgres.Read` and so on) are INTERNAL with no `db.*` attributes, and it
  ships no pgx tracer. It cannot, by config.
- **Bifrost 2.7.0** keeps its config store in Postgres through GORM with no
  OpenTelemetry plugin, and its `otel` plugin sends only gen_ai spans. It
  cannot.
- **OpenViking** (ghcr.io/jasperhg90/openviking at tag v0.5.6-2) runs every
  Postgres call through psycopg 3.2.3 (the ov-postgres adapter and ov-ext's
  delta store), already sends traces to the Alloy on its node at
  `127.0.0.1:4319` from `ov.conf.json`'s `observability.traces` block, and
  installs OpenViking's TracerProvider globally. Its own `ov_postgres.*` spans
  are INTERNAL with no `db.*` attributes, so they do not count. What it lacks
  is `opentelemetry-instrumentation-psycopg`, which emits a CLIENT span per
  statement with `db.system=postgresql`, `db.name`, `db.statement` (with
  placeholders, never the parameter values, by default) and `net.peer.name`.
- Redis: embark is the only Redis client and sends no traces. Out of scope.

No service can do it with a config or env change alone. The smallest change
is in OpenViking, whose derived image this repository already builds:

1. **The image.** `applications/openviking/Dockerfile.openviking` adds one
   step: `/usr/local/bin/python3.13 -m pip --python /app/.venv/bin/python
   install --no-deps opentelemetry-instrumentation-psycopg==0.61b0
   opentelemetry-instrumentation-dbapi==0.61b0`. 0.61b0 is the
   `opentelemetry-instrumentation` version the base venv already carries
   (API and SDK 1.40.0), and `--no-deps` keeps them. This is not the
   `--target site-packages` shape the Dockerfile's other steps use:
   `opentelemetry/` is a namespace package the venv already holds, so without
   `--upgrade` pip skips it and nothing imports, and with `--upgrade` it
   replaces the whole folder and deletes the SDK
   (spike:openobserve-databases-view/1). The Dockerfile comment says why the
   shape differs. The operator builds and pushes
   the image (`just build`, `just push`; nothing in CI builds it) as
   `v0.5.6-3`, and `openviking_image` in
   `deployments/applications/services.tf` moves to that tag.
2. **Turning it on with env, not code.** The openviking task in
   `deployments/applications/services/openviking.hcl` sets `PYTHONPATH` to
   the `opentelemetry/instrumentation/auto_instrumentation` folder in the
   venv's site-packages. Python then runs that folder's `sitecustomize` at
   start, which instruments every installed instrumentor before `ov_ext`
   imports psycopg. With no distro or configurator installed it sets no
   TracerProvider, so the psycopg spans use a proxy tracer that resolves to
   the provider OpenViking installs later, and leave through the same
   exporter as today's spans. This held for pools opened before and after
   OpenViking's `init_tracer` and for a bare `psycopg.connect`, with one
   harmless "already instrumented" log line from the asyncio instrumentor
   (spike:openobserve-databases-view/1). No new port, token or Alloy change: Alloy's
   OTLP receiver already forwards every span to OpenObserve.
3. **Knowledge.** `.okf/components/openviking-service.md` (the image
   section) gains the instrumentation and the `PYTHONPATH` trap: drop the
   env line and the page empties with nothing logged.
   `.okf/components/openobserve.md` records what makes a Databases row and
   which services cannot send one.

A test pins the Dockerfile step (both packages at 0.61b0, `--no-deps`,
installed with `--python /app/.venv/bin/python` and never with `--target`)
and the `PYTHONPATH` env on the openviking task.

A known gap: the page's instance view (`/db_monitoring/instances`) stays
empty, because it is built from `postgresql_*` metrics, which this plan does
not add (spike:openobserve-databases-view/1). The databases list and the
query list fill; instance health stays on the Postgres dashboard.

No client data: spans carry statements with placeholders, so OpenObserve
holds table and column names, not document contents. The spike outputs and
this plan use invented names only.

The outcome that shows it worked: after the apply and one rollup interval,
Infra > Databases lists one `postgresql` instance at the Postgres node's
address with namespace `openviking`, and its query list shows OpenViking's
statements with call counts above zero.

## Problems

- P1: No cluster service sends database client spans: OpenFGA's and OpenViking's Postgres spans are INTERNAL with no db.* attributes, Bifrost traces no queries, so Infra > Databases has no rows

## Goals

- G1: The operator sees the cluster's Postgres in OpenObserve's Infra > Databases page, with real query rows, without a code change to any service

## Outcomes

### O1: OpenViking sends a database client span for each Postgres statement, and Infra > Databases lists the cluster's Postgres with its queries
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/openviking/Dockerfile.openviking`, `deployments/applications/services.tf`, `deployments/applications/services/openviking.hcl`, `new:cli/tests/test_openviking_db_tracing.py`, `.okf/components/openviking-service.md`, `.okf/components/openobserve.md`
- checked by: a test that the Dockerfile installs opentelemetry-instrumentation-psycopg and -dbapi at 0.61b0 with `--no-deps` through `pip --python /app/.venv/bin/python` and no `--target`, that `openviking_image` names the new tag, and that the openviking task sets `PYTHONPATH` to the auto_instrumentation folder; after the apply, OpenObserve's default traces stream holds CLIENT spans from service openviking with `o2_db_system` postgresql, and after one rollup interval Infra > Databases lists the Postgres instance with namespace openviking and a non-empty query list (the instances view stays empty, a known gap); OpenObserve's memory peak in the first day is recorded and shows no OOM restart
- seen by: operator

## Could invalidate this plan

- R1: The env-only activation does not work in this image: no psycopg instrumentation matches the venv's `opentelemetry-instrumentation`, the auto_instrumentation `sitecustomize` fails without a distro, or pooled connections are missed, so no CLIENT spans leave. Settled by spike:openobserve-databases-view/1 (exit 0): the venv has 0.61b0 with SDK 1.40.0, the psycopg and dbapi 0.61b0 packages load, and with `PYTHONPATH` on the auto_instrumentation folder 12 statements through pools opened before and after `init_tracer` and a bare connect gave 12 CLIENT spans with `db.system`, `db.name`, `db.statement` (placeholders only) and `net.peer.name`. It changed the install step to `pip --python /app/.venv/bin/python`, because `--target` skips or deletes the `opentelemetry/` namespace package. It ran a script, not the real `ov_ext` server; the after-apply check in O1 covers that.
- R2: OpenObserve v1.2.0 does not make Databases rows from the psycopg instrumentation's attribute set, or needs more than those spans and the default `ZO_DB_MONITORING_ENABLED`. Settled by spike:openobserve-databases-view/1 (exit 0): on the production digest and env the spans were stamped, and `/api/default/db_monitoring/databases` and `/queries?system=postgresql` returned rows from the live tail and again after the first 900 s rollup. `/instances` stayed empty because it needs metrics, a known gap the intent states.
- R3: A span per OpenViking statement adds enough trace volume, and the rollup job and page enough load, to push OpenObserve past its memory limit, which leaves little room at 1024 MiB when log dashboards are open (spike:openobserve-log-dashboards/4, spike:openobserve-log-dashboards/5). Settled at the 1536 MiB that openobserve-logs sets, so this ticket depends on it: live, openviking ran 12.8k-14.7k transactions/day (peak 5 min 2.03/s), at least 10-11.5% more spans (a floor: transactions, not statements; at least 29% if every ov_postgres operation runs one statement) on today's 128k/day; at 2x that peak over two rollups with 24 h Databases reads every 30 s, OpenObserve peaked at 439 MiB anon, about 250 above idle, with no OOM (spike:openobserve-databases-view/2). With both loads together under 1536m (one day of logs, the Databases spans at 4.1/s with two rollups and 24 h reads every 30 s, then three 24 h opens of the 13 log panels and two 24 h tabs), every query returned 200 with no OOM; the highest peak was 1361 MiB anon on a second two-tab step, 19 MiB under the 1380 bar (spike:openobserve-databases-view/4), and the same load peaked at 1261 in an earlier run (spike:openobserve-databases-view/3, exit 1 on a script bug, memory numbers valid). The margin is thin only for two 24 h log tabs at once, a range picked by hand: the log dashboards open on the last hour (openobserve-log-dashboards), where 60 opens at 1536m peaked at 696 MiB (spike:openobserve-logs/10), so normal use with these spans stays near 950 MiB. O1's after-apply check records OpenObserve's peak memory for a day. Limits: local disk, x86, invented data, OTLP sent straight to OpenObserve, another spike sharing the host.
