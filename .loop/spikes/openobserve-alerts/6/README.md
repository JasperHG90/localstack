---
type: spike
title: Spike openobserve-alerts/6
description: does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:08:01+00:00'
slug: openobserve-alerts
n: 6
outcome_written: true
---

# Spike openobserve-alerts/6

does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r2
```

## Outcome

**R2 does not hold (9/9 checks, exit 0).** Local docker: OpenObserve Enterprise v1.2.0 fed by Prometheus v3.2.1 remote_write, an invented exporter on two ports and a dead target, with an HTTP sink as the destination.
- A scheduled PromQL alert (`query_condition.type: promql`, `promql_multi_alert: true`) on `1 - lab_provider_healthy` sent one notification per firing series, 4 per evaluation, each with its own `{instance}` and `{provider}` filled into the template. The healthy series never notified. `up == 0` with `operator <=, value 0` named the dead instance. Without `promql_multi_alert` there is one message, with `{instance}` joined as "a, b" and `{rows}` one line per series. A label the series lacks stays as the literal text `{provider}`.
- `absent(up{job="nosuch"})`, `absent(nosuch_metric)`, `absent_over_time(up{job="nosuch"}[5m])` and `absent_over_time(nosuch_metric[5m])` each return 1 from `/api/default/prometheus/api/v1/query`, never an error, and each fired as an alert. Present series return empty and the `absent_over_time(up{job="prometheus"}[5m])` control never fired.
- Traps: `trigger_condition.frequency` counts minutes, not seconds as the OpenAPI says (60 meant hourly). With `silence: 0` the alert re-notifies every evaluation. Alert create returns 404 when `stream_name` does not exist yet. The SSRF guard refuses a private-IP destination unless `ZO_SSRF_ALLOWED_HOSTS` names its host. The data ran on tmpfs because the docker disk was full. Not tested: rules with `by()` aggregation, or a stream that existed and then went silent.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
