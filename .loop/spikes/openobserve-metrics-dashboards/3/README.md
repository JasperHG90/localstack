---
type: spike
title: Spike openobserve-metrics-dashboards/3
description: does Prometheus v3.2.1 remote_write deliver to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token as basic_auth password, does that token get 401 on PromQL query/query_range/series/label values, and does Prometheus survive a 120 s OpenObserve outage without restart and backfill?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:06:07+00:00'
slug: openobserve-metrics-dashboards
n: 3
outcome_written: false
---

# Spike openobserve-metrics-dashboards/3

does Prometheus v3.2.1 remote_write deliver to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token as basic_auth password, does that token get 401 on PromQL query/query_range/series/label values, and does Prometheus survive a 120 s OpenObserve outage without restart and backfill?

The command exited 0:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r1.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r1.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/common.py`, which the command used
