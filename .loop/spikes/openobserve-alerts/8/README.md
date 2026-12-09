---
type: spike
title: Spike openobserve-alerts/8
description: can one OpenObserve v1.2.0 destination and template render each PromQL alert's own message (description, context_attributes or row_template with per-series labels substituted), can an alert override its destination's template, and does an alert on stream "up" fire once a metric that did not exist at create appears?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:26:17+00:00'
slug: openobserve-alerts
n: 8
outcome_written: false
---

# Spike openobserve-alerts/8

can one OpenObserve v1.2.0 destination and template render each PromQL alert's own message (description, context_attributes or row_template with per-series labels substituted), can an alert override its destination's template, and does an alert on stream "up" fire once a metric that did not exist at create appears?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-msg/spike_msg.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_msg.py`: a copy of `/tmp/claude-1000/spike-alerts-msg/spike_msg.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-msg/common.py`, which the command used
