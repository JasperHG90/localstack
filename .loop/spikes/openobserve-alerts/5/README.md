---
type: spike
title: Spike openobserve-alerts/5
description: does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:02:09+00:00'
slug: openobserve-alerts
n: 5
outcome_written: true
---

# Spike openobserve-alerts/5

does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r3
```

## Outcome

**Did not run: the docker host ran out of disk (exit 1).** `docker network create` failed with "no space left on device" before any container started, so nothing about R3 was measured. The disk was being filled by something outside this spike. A later spike repeats the run with data on tmpfs. This spike does not settle R3.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
