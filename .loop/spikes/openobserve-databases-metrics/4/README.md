---
type: spike
title: Spike openobserve-databases-metrics/4
description: with the postgresql receiver at collection_interval 60s (query samples and the five metrics every 60 s) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:14:09+00:00'
slug: openobserve-databases-metrics
n: 4
outcome_written: false
---

# Spike openobserve-databases-metrics/4

with the postgresql receiver at collection_interval 60s (query samples and the five metrics every 60 s) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_60s.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_dbm_60s.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_60s.py`, which the command used
