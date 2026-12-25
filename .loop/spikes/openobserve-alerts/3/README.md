---
type: spike
title: Spike openobserve-alerts/3
description: can OpenObserve v1.2.0 alerts be found by name and diffed against a desired body so a find-by-name + PUT-if-changed push sends no notification, and does a same-body PUT reset the silence window (with an untouched control alert)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:51:06+00:00'
slug: openobserve-alerts
n: 3
outcome_written: true
---

# Spike openobserve-alerts/3

can OpenObserve v1.2.0 alerts be found by name and diffed against a desired body so a find-by-name + PUT-if-changed push sends no notification, and does a same-body PUT reset the silence window (with an untouched control alert)?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r14/r4b_idempotent.py
```

## Outcome

Exit 0: a find-by-name plus PUT-if-changed push works without re-notifying. Templates and destinations are keyed by name in the path. A second POST of either gets 400 "same name already exists", and a same-body PUT returns 200. Alerts have no unique name: a second POST of the same name gets 200 and mints a new id. So find each alert in `GET /api/v2/default/alerts?alert_name_substring=NAME`, keep only exact name matches, and never POST a name the list already holds.
`GET /api/v2/default/alerts/{id}` gave back every field sent, so a diff finds no change on all 3 alerts and an unchanged alert is never PUT. During the 150 s after the PUTs, the control alert (silence 10 min, no PUT) sent 0 messages.
Trap: a **same-body PUT resets the silence window**. alert_a was notified again 7 s after its PUT, inside its 10-minute silence, and `last_triggered_at` moved. An alert with `suppress_repeats: true` given the same PUT sent nothing (its `last_triggered_at` moved, but no message went out). So the push MUST skip unchanged alerts, or set `suppress_repeats`, and any real change to an alert that is firing costs one repeat message.
This settles R4, with the duplicate-name and PUT-resets-silence limits above. Ran once, locally, as root. A token without PUT rights reads destination URLs cut to the origin.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4b_idempotent.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/r4b_idempotent.py`, which the command used
- `files/fake_telegram.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/fake_telegram.py`, which the command used
