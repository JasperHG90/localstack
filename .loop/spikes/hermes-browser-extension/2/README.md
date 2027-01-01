---
type: spike
title: Spike hermes-browser-extension/2
description: Do streamed answers and Hermes Browser Extension 0.5.0's WebSocket survive this repo's HAProxy settings (300 s timeouts, TLS), 6 idle minutes and a tool call over 300 seconds, and which paths does the extension request?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:18:52+00:00'
slug: hermes-browser-extension
n: 2
outcome_written: true
---

# Spike hermes-browser-extension/2

Do streamed answers and Hermes Browser Extension 0.5.0's WebSocket survive this repo's HAProxy settings (300 s timeouts, TLS), 6 idle minutes and a tool call over 300 seconds, and which paths does the extension request?

The command exited 0:

```
uv run --no-project --python /tmp/claude-1000/s/423458436875/scratchpad/browser-spike/venv/bin/python python /tmp/claude-1000/s/423458436875/scratchpad/browser-spike/r2.py
```

## Outcome

Streaming and browser control work through HAProxy 3.1.17 with this repo's `global`, `defaults` and `https_in` bind line, and a backend like `hermesgw`. This settles risk 2 for reading, clicking and chatting.

- **Run:** the answer appeared part by part in the panel (8 parts in 7 s). One WebSocket lived 734 s, through 370 idle seconds and a tool call of 320 s. `tab_snapshot` and an approved click worked after the idle time, and `tab_snapshot` in the same turn after the long call.
- **A chat call without streaming does fail:** HAProxy answered 504 after 300 s, while Hermes went on with the turn. The panel's chat streams, and Hermes sends a keepalive there. From the source: the quick side question (`/btw`) and some fallbacks do not stream.
- **Refusing paths did no harm here.** `/p/`, `/api/jobs` and `/api/cron` got 403, and all of the above still worked.

**Paths seen, needed for the above or answered 200:** GET `/health`, `/v1/capabilities`, `/v1/models`, `/v1/skills`, `/v1/toolsets`, `/v1/runs/{id}`, `/api/model/options`, `/api/sessions`, `/api/sessions/{id}`, `/api/sessions/{id}/messages`. POST `/api/sessions`, `/api/sessions/{id}/chat/stream`. Under `/api/plugins/hermes-browser-extension`: GET `/status`, `/profiles`, `/control/ws`, POST `/control/register`.
**Seen and refused or absent:** 403 on `/api/jobs`, `/api/cron/jobs`, `/p/default/api/sessions`. 404 from Hermes on `/api/status`, `/v1/profiles`, and POST `/v1/browser-control/register`, which the extension tries before the plugin's route. What it does when a proxy answers that one with 403 was not run: from the source, only 404 or 405 makes it go on to the plugin's route.

**In the source, not seen in this run:** PATCH `/api/sessions/{id}`, POST `/api/sessions/{id}/chat`, `/fork`, `/model` and `/compress`, POST `/v1/runs/{id}/stop`, `/steer`, `/approval` and `/clarify`, POST `/v1/chat/completions`, GET `/health/detailed`, and the plugin's `/context`, `/context/status`, `/actions`, `/profiles/{name}/avatar` and `/profiles/{name}/settings`. This list may not be complete.

Limits: the three refusals are not the allowlist the plan wants, so that list needs its own test. Hermes saw the proxy as 127.0.0.2. Chrome was told to accept the self-signed certificate. A closed panel, a sleeping computer and the real edge were not run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/r2.py`, which the command used
- `files/r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/r1.py`, which the command used
- `files/panel.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/panel.py`, which the command used
- `files/harness.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/browser-spike/harness.py`, which the command used
