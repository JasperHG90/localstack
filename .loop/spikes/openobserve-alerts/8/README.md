---
type: spike
title: Spike openobserve-alerts/8
description: can one OpenObserve v1.2.0 destination and template render each PromQL alert's own message (description, context_attributes or row_template with per-series labels substituted), can an alert override its destination's template, and does an alert on stream "up" fire once a metric that did not exist at create appears?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:26:32+00:00'
slug: openobserve-alerts
n: 8
outcome_written: true
---

# Spike openobserve-alerts/8

can one OpenObserve v1.2.0 destination and template render each PromQL alert's own message (description, context_attributes or row_template with per-series labels substituted), can an alert override its destination's template, and does an alert on stream "up" fire once a metric that did not exist at create appears?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-msg/spike_msg.py
```

## Outcome

**The risk does not hold (exit 0).** Same local stack as spike 6, data on tmpfs. One destination with one template served 5 PromQL alerts (`promql_multi_alert: true`) with different label sets: provider+instance, job+instance, no labels (`count(up)`), an override, and a late metric. 20 POSTs arrived.
- **`{alert_description}` works.** The alert's `description` is printed with that series' labels filled in: "DESC provider alpha at …:8000 unhealthy", "DESC job dead target …:8999 down", "DESC 2 targets". No literal `{x}` was left in any of 12 hits. `{description}` is not a variable and stays literal.
- **`row_template` via `{rows}` works too.** Each message's `{rows}` holds that one series' row, with labels filled in and no escaping problems for plain text ("ROW job=dead instance=…:8999"). Multi-series rows were not tested here, and spike 1 found that values with a quote or newline get escaped twice.
- **`context_attributes` values are NOT expanded.** `{msg}` printed the raw value with `{provider}` and `{instance}` left in it. So use them only for fixed text.
- **An alert-level `"template": "NAME"` overrides the destination's template.** It is stored, read back, and used on all 4 hits.
- **`stream_name: "up"` works for a PromQL alert on another metric that does not exist yet.** It was created with 200. The metric appeared at +131 s and the alert first fired at +174 s, the first evaluation after that. Limit: ran once, for 3 minutes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_msg.py`: a copy of `/tmp/claude-1000/spike-alerts-msg/spike_msg.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-msg/common.py`, which the command used
