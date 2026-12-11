---
type: spike
title: Spike openobserve-databases-metrics/3
description: with the planned postgresql receiver (query samples to _o2_dbm_server, backends, connection.max, blks_hit, blks_read, deadlocks; top_query off) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T08:38:54+00:00'
slug: openobserve-databases-metrics
n: 3
outcome_written: false
---

# Spike openobserve-databases-metrics/3

with the planned postgresql receiver (query samples to _o2_dbm_server, backends, connection.max, blks_hit, blks_read, deadlocks; top_query off) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_1536.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_dbm_1536.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_1536.py`, which the command used
