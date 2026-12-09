---
type: spike
title: Spike openobserve-alerts/2
description: can OpenObserve v1.2.0 alerts, destinations and templates be found by name and updated in place by PUT without a second POST duplicating them, and does a same-body alert PUT keep last_triggered_at and the silence window (no re-notify)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:46:50+00:00'
slug: openobserve-alerts
n: 2
outcome_written: false
---

# Spike openobserve-alerts/2

can OpenObserve v1.2.0 alerts, destinations and templates be found by name and updated in place by PUT without a second POST duplicating them, and does a same-body alert PUT keep last_triggered_at and the silence window (no re-notify)?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-alerts-r14/r4_idempotent.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_idempotent.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/r4_idempotent.py`, which the command used
- `files/fake_telegram.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/fake_telegram.py`, which the command used
