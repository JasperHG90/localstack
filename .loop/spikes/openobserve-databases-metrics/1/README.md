---
type: spike
title: Spike openobserve-databases-metrics/1
description: does renaming psycopg CLIENT spans' peer address 192.168.2.30 -> firebat make OpenObserve Enterprise v1.2.0's Databases Metrics host panels (CPU, memory, network, disk) match hostmetrics host.name=firebat, and keep Top queries and Slowest calls whole under one instance?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:51:37+00:00'
slug: openobserve-databases-metrics
n: 1
outcome_written: false
---

# Spike openobserve-databases-metrics/1

does renaming psycopg CLIENT spans' peer address 192.168.2.30 -> firebat make OpenObserve Enterprise v1.2.0's Databases Metrics host panels (CPU, memory, network, disk) match hostmetrics host.name=firebat, and keep Top queries and Slowest calls whole under one instance?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r2/r2_host_join.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_host_join.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r2/r2_host_join.py`, which the command used
