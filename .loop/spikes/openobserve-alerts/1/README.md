---
type: spike
title: Spike openobserve-alerts/1
description: does an OpenObserve v1.2.0 http alert destination POST valid Telegram sendMessage JSON (chat_id, parse_mode HTML, text with labels) when row values hold a quote and a newline, and does it send a recovered message?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:41:15+00:00'
slug: openobserve-alerts
n: 1
outcome_written: true
---

# Spike openobserve-alerts/1

does an OpenObserve v1.2.0 http alert destination POST valid Telegram sendMessage JSON (chat_id, parse_mode HTML, text with labels) when row values hold a quote and a newline, and does it send a recovered message?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-alerts-r14/r1_telegram.py
```

## Outcome

Exit 0. An OpenObserve Enterprise v1.2.0 `http` destination (method post, header `Content-Type: application/json`) with a custom template `{"chat_id":..,"parse_mode":"HTML","text":"<b>[{alert_status}] {alert_name}</b>\n{rows}"}` POSTed 3 bodies to a fake at `/bot<invented-token>/sendMessage`. All 3 parsed as JSON, with chat_id, parse_mode and the alert name and both `host` labels in `text`. The first came 12 s after the alert was created.
A recovered message is sent: with `notify_on_recovery: true` the third POST was `[resolved] disk_full_inv` with an empty `{rows}`. With `silence: 0` the alert notified twice while it was firing.
Limits the plan has to deal with: row values are escaped twice, so Telegram would show `disk \"sdz\" full\nsecond line` with the backslashes and no real line break. `<` and `&` in values pass through raw, and Telegram's HTML parse_mode refuses unknown tags such as `<tag>` (known API behavior, not tested here). So either drop parse_mode or keep raw values out of `{rows}`.
The SSRF guard refuses private-IP destination URLs (`ZO_SSRF_ALLOWED_HOSTS` was set to the fake only). Whether orangepi4a can reach api.telegram.org is a production check this spike does not cover.
This settles R1 for delivery and recovery. The escaping is a template-design constraint, not a blocker.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_telegram.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/r1_telegram.py`, which the command used
- `files/fake_telegram.py`: a copy of `/tmp/claude-1000/spike-alerts-r14/fake_telegram.py`, which the command used
