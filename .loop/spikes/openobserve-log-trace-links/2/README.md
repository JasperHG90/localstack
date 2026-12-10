---
type: spike
title: Spike openobserve-log-trace-links/2
description: does OpenObserve Enterprise v1.2.0's log view link a nomad row's trace_id column to its trace in the default traces stream, and which setting does it need?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:08:08+00:00'
slug: openobserve-log-trace-links
n: 2
outcome_written: true
---

# Spike openobserve-log-trace-links/2

does OpenObserve Enterprise v1.2.0's log view link a nomad row's trace_id column to its trace in the default traces stream, and which setting does it need?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/tl_r1_link.py
```

## Outcome

**R1 holds in part (exit 0, but only with a setting): a `trace_id` column gets a "View Trace" link only when `O2_SERVICE_STREAMS_ENABLED=false`. With the default env, which is what `openobserve.hcl` runs today (it does not set the variable), the column alone shows no button.** Local docker, invented data. There was no browser: the rule was read from the UI bundle the server serves (`useViewTraceAction` chunk), then evaluated against each instance's real `/api/default/config`, org settings and `nomad` row. The trace lookup the route asks for was then run.
- The served rule: `showViewTraceBtn = !hiddenMenus.traces && !(zoConfig.service_streams_enabled !== false) && row[org.trace_id_field_name]`. The route is `traceDetails` with `stream` = the first traces stream (or the one picked), `trace_id` = that column, from/to = row `_timestamp` ±15 min, and `span_id` optional.
- Org settings default `trace_id_field_name: "trace_id"`, so the planned column name matches without any change. No `span_id` column is needed.
- Default env: `service_streams_enabled: true`, so no button. Instead the detail drawer shows "Correlated logs/metrics/traces" tabs. Those tabs first need the service-streams correlation to match the log to a service; only then do they look up a `trace_id` from the record or the body. A `nomad` row has no service identity, and this spike did not check that path in a browser.
- With `O2_SERVICE_STREAMS_ENABLED=false`: `service_streams_enabled: false`, and the rule is true for the row. The traces stream list was `['default']`, and the route's lookup (`trace_id = '<row value>'` in `default`, ±15 min) found both spans. `traces/latest?filter=trace_id=...` also returned the trace.
- So R1 is real as written: the ticket needs `O2_SERVICE_STREAMS_ENABLED = "false"` in the OpenObserve job env, which also turns off service-streams correlation (side effects not measured). Limits: the rendered UI was not clicked, and the trace was sent by OTLP JSON straight to OpenObserve.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tl_r1_link.py`: a copy of `/tmp/claude-1000/spike-logviews/tl_r1_link.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
