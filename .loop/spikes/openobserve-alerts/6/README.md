---
type: spike
title: Spike openobserve-alerts/6
description: does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:07:44+00:00'
slug: openobserve-alerts
n: 6
outcome_written: false
---

# Spike openobserve-alerts/6

does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r2
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
