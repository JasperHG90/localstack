---
type: spike
title: Spike openobserve-databases-metrics/2
description: does the contrib postgresql receiver 0.166.0 (query samples, top queries, pg_monitor login) fill OpenObserve Enterprise v1.2.0's _o2_dbm_server and the Infra > Databases Metrics tab (Database load chart, postgresql_* panels), which names and attributes do they read, and does it work without pg_stat_statements?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:57:02+00:00'
slug: openobserve-databases-metrics
n: 2
outcome_written: true
---

# Spike openobserve-databases-metrics/2

does the contrib postgresql receiver 0.166.0 (query samples, top queries, pg_monitor login) fill OpenObserve Enterprise v1.2.0's _o2_dbm_server and the Infra > Databases Metrics tab (Database load chart, postgresql_* panels), which names and attributes do they read, and does it work without pg_stat_statements?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r1r3/dbm_spike.py
```

## Outcome

**Exit 0: R1 and R3 do not hold.** Local OpenObserve Enterprise v1.2.0 (production digest and env minus S3/OpenFGA, ZO_DB_MONITORING_* unset), two postgres:18-alpine servers (`plain` with no pg_stat_statements, `pss` with it preloaded), and contrib collector 0.166.0 (production digest) with a pg_monitor login, query_sample_collection, top_query_collection and `events: db.server.query_sample/top_query: {enabled: true}`. 200 s of load (5 sessions per server).
- **R1.** No OpenObserve setting is needed. Logs go to `/api/default/v1/logs` with header `stream-name: _o2_dbm_server`, the shape of OpenObserve's own collector recipe in its web bundle. OpenObserve stamps `o2_dbm_*` columns on ingest: query samples become `o2_dbm_kind=activity` and top queries become `top_query`. `o2_dbm_instance` is the resource `server.address`, the receiver endpoint's host with no port. `o2_dbm_database` is `db.namespace`. The **Database load** chart is SQL over `_o2_dbm_server` (copied from chunk metricsPanels.43jUUHcd.js) on activity rows that are not idle, filtered by engine, instance and database, split by `o2_dbm_wait_event`. On `plain` it returned **21 points** (CPU, PgSleep, WalSync), and `/db_monitoring/activity` returned 92 rows. The other Metrics panels are PromQL on `postgresql_*` streams, matched by `service_instance_id=~"<instance>(:port)?"` (the receiver sends `host:5432`) and `postgresql_database_name`. Connections (`postgresql_backends`) and connection limit (`postgresql_connection_max`) are on by default. Cache hit ratio needs `postgresql.blks_hit` and `postgresql.blks_read`, and Deadlocks needs `postgresql.deadlocks`: all three are off by default, and once turned on all four panels returned series. Replication lag stays empty with no replica. Every other `postgresql_*` stream gets its own generic panel, 22 streams in this run.
- **R3.** The load chart and Activity need no pg_stat_statements: `plain` filled them from pg_stat_activity samples alone. pg_stat_statements feeds only server-side Top queries: `/server_queries` returned 45 rows on `pss` with `server_queries_capture: on` and 0 on `plain`. On `plain`, `db.server.top_query` logs a "relation pg_stat_statements does not exist" error every 15 s, so turn that event off. With the extension, it must exist in the `postgres` database the receiver connects to, and EXPLAIN fails without SELECT on app tables (empty plans).
- `/server_samples` stayed `capture: off` on both servers: it reads statement-duration logs (`log_min_duration_statement` via filelog, or `dbm_server_logs`), not this receiver. It is not a Metrics tab panel.
- Limits: one 200 s run, local disk, arm64, invented tables. The rollup and OpenObserve memory (R4) were not measured. stdout.txt is cut at 20 kB, so the PromQL panel lines are in this outcome only.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbm_spike.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r1r3/dbm_spike.py`, which the command used
