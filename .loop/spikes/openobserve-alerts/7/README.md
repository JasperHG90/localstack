---
type: spike
title: Spike openobserve-alerts/7
description: does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:15:16+00:00'
slug: openobserve-alerts
n: 7
outcome_written: true
---

# Spike openobserve-alerts/7

does an OpenObserve Enterprise v1.2.0 PromQL alert hold a pending duration (pending_period_sec) before notifying, and do min_over_time((expr)[10m:1m]) and [26h:5m] subqueries run in its PromQL, matching Prometheus?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r3
```

## Outcome

**R3 does not hold: both options work (9/9 checks, exit 0).** Same local stack as spike 6 (Enterprise v1.2.0, Prometheus v3.2.1 remote_write, invented exporter, HTTP sink).
- **Pending duration exists.** `pending_period_sec` is a top-level alert field and reads back as stored. With `pending_period_sec: 180` and the condition always true, the first notification came at +194 s, and history showed status `pending` until then. Its twin with 0 notified at +4 s.
- **Subqueries run.** `min_over_time((1 - lab_provider_healthy)[10m:1m])`, `[26h:5m]` and `min_over_time((lab_provider_healthy < bool 1)[26h:5m])` returned the same 6 series and values from OpenObserve's query API as from Prometheus itself at the same timestamp. The `[10m:1m]` and `[26h:5m]` alerts fired. A `[26h:5m]` query run before data has crossed a 5-minute step boundary returns empty, and Prometheus does the same.
- Limits: the pending test held the condition for 3 minutes only. Not tested: whether pending resets when the condition clears partway, a pending period of hours, or a subquery over a full 26 hours of data. Data ran on tmpfs.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
