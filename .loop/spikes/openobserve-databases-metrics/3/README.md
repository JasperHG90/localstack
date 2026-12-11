---
type: spike
title: Spike openobserve-databases-metrics/3
description: with the planned postgresql receiver (query samples to _o2_dbm_server, backends, connection.max, blks_hit, blks_read, deadlocks; top_query off) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:39:23+00:00'
slug: openobserve-databases-metrics
n: 3
outcome_written: true
---

# Spike openobserve-databases-metrics/3

with the planned postgresql receiver (query samples to _o2_dbm_server, backends, connection.max, blks_hit, blks_read, deadlocks; top_query off) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_1536.py
```

## Outcome

**Exit 1: R4 holds. Peak anon 1444 MiB against the 1380 bar. No OOM kill and no restart.** This is spike:openobserve-databases-view/4's harness, unchanged: 4.6M invented log lines, flushed, then a fresh container under 1536m with a 60 lines/s trickle, a 4.5 h span backfill, psycopg spans at 4.1/s, two rollups, and 24 h Databases reads from two tabs every 30 s. Added on top: one day of `_o2_dbm_server` query samples (343,200 rows: 40 rows per 10 s poll, an assumed production backend count), one day of the five `postgresql_*` metrics for 8 databases (283,140 points), and a live contrib 0.166.0 collector with the plan's config. That config is limited to the five metrics, query samples on, top_query off, `server.address=firebat`, 128m. It scraped a postgres:18 with about 43 backends. Each 30 s tick also read the Metrics tab over 24 h per tab: the Database load SQL, four PromQL panels, and activity, instances, instance_metrics and badges.
- Peak anon per step (anon at step start): open 1 **1417** (1085), open 2 1063 (896), open 3 1194 (715), two tabs plus Metrics **1444** (890), the same after rollup 2 **1442** (917). Spike 4 got 967, 968, 1023, 1299 and 1361 on the same steps. Before rollup 1, live load alone peaked at **1247**, against 527 in spike 4. Idle was 258.
- Every read returned 200: 116 Metrics tab reads per panel, and 112 per Databases endpoint. The slowest was 22 s, a log panel during the two-tab step. Database load returned 101 points, and the live firebat activity rows landed (324 in the last 10 min). Exactly five `postgresql_*` streams were created. The collector ran at 92 of its 128 MiB with no errors.
- What it rules out: the plan as written does not fit the 1380 bar. The overshoot is about 60-80 MiB, and spike 4 showed runs differ by about 100 MiB. Anon stayed under the 1536 hard limit in this run, but the margin to a kill is small.
- What it does not settle: which part costs the memory. It could be the Metrics tab reads every 30 s (instance_metrics returns 20,000 rows, and Database load scans the day of samples), the bigger stream, or ingest. A run without the Metrics tab reads would tell them apart. Limits: one run, arm64, local disk, invented data, the 40 rows/poll guess, and another OpenObserve spike sharing the host.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_dbm_1536.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_1536.py`, which the command used
