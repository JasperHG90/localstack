---
type: spike
title: Spike openobserve-databases-metrics/2
description: does the contrib postgresql receiver 0.166.0 (query samples, top queries, pg_monitor login) fill OpenObserve Enterprise v1.2.0's _o2_dbm_server and the Infra > Databases Metrics tab (Database load chart, postgresql_* panels), which names and attributes do they read, and does it work without pg_stat_statements?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:56:38+00:00'
slug: openobserve-databases-metrics
n: 2
outcome_written: false
---

# Spike openobserve-databases-metrics/2

does the contrib postgresql receiver 0.166.0 (query samples, top queries, pg_monitor login) fill OpenObserve Enterprise v1.2.0's _o2_dbm_server and the Infra > Databases Metrics tab (Database load chart, postgresql_* panels), which names and attributes do they read, and does it work without pg_stat_statements?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r1r3/dbm_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbm_spike.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r1r3/dbm_spike.py`, which the command used
