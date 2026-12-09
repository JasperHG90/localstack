---
type: spike
title: Spike openobserve-alerts/7
description: does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:14:57+00:00'
slug: openobserve-alerts
n: 7
outcome_written: false
---

# Spike openobserve-alerts/7

does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r3
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
