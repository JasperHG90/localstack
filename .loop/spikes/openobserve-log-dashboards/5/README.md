---
type: spike
title: Spike openobserve-log-dashboards/5
description: 'which setting keeps the Services and Cluster Overview log panels under 900 MiB in a 1024m OpenObserve v1.2.0 with one day of logs, over three repeated opens: a 1 h or 6 h dashboard range, ZO_QUERY_THREAD_NUM=2, or ZO_FEATURE_QUERY_QUEUE_ENABLED=true at 24 h?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:39:49+00:00'
slug: openobserve-log-dashboards
n: 5
outcome_written: false
---

# Spike openobserve-log-dashboards/5

which setting keeps the Services and Cluster Overview log panels under 900 MiB in a 1024m OpenObserve v1.2.0 with one day of logs, over three repeated opens: a 1 h or 6 h dashboard range, ZO_QUERY_THREAD_NUM=2, or ZO_FEATURE_QUERY_QUEUE_ENABLED=true at 24 h?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logdash-mem/r5_mitigate.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r5_mitigate.py`: a copy of `/tmp/claude-1000/spike-logdash-mem/r5_mitigate.py`, which the command used
