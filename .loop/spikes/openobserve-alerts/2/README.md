---
type: spike
title: Spike openobserve-alerts/2
description: can OpenObserve v1.2.0 alerts, destinations and templates be found by name and updated in place by PUT without a second POST duplicating them, and does a same-body alert PUT keep last_triggered_at and the silence window (no re-notify)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:47:18+00:00'
slug: openobserve-alerts
n: 2
outcome_written: true
---

# Spike openobserve-alerts/2

can OpenObserve v1.2.0 alerts, destinations and templates be found by name and updated in place by PUT without a second POST duplicating them, and does a same-body alert PUT keep last_triggered_at and the silence window (no re-notify)?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-alerts-r14/r4_idempotent.py
```

## Outcome

Exit 1, and the run is confounded, so spike 3 is the one to cite. What it showed: a second POST of a template or a destination with the same name gets 400 "... with the same name already exists". GET and PUT by name in the path work, and root reads back the full destination URL. A second POST of an **alert** with the same name returns 200 and mints a second id, so alert names are not unique, even though the API doc says they are. The list filter `alert_name_substring` finds both.
That duplicate also fired, so the re-notify counts here cannot be pinned to one alert. A same-body PUT kept `last_triggered_at` when read right after the PUT, but one alert was notified again about 90 s after its first notification, inside its 10-minute silence. Spike 3 measures this cleanly.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_idempotent.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/r4_idempotent.py`, which the command used
- `files/fake_telegram.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/fake_telegram.py`, which the command used
