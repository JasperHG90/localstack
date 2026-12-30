---
type: spike
title: Spike alerts-trigger-diagnosis/1
description: Can Hermes 0.23.4 serve a second webhook route with a secret of its own, taken from an environment variable, that delivers to Telegram without writing to the chat's history?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T09:52:44+00:00'
slug: alerts-trigger-diagnosis
n: 1
outcome_written: true
---

# Spike alerts-trigger-diagnosis/1

Can Hermes 0.23.4 serve a second webhook route with a secret of its own, taken from an environment variable, that delivers to Telegram without writing to the chat's history?

The command exited 0:

```
uv run python /tmp/claude-1000/s/475945622556/scratchpad/spike-r2/drive_r2.py
```

## Outcome

Settles R2: the risk does not hold. Hermes 0.23.4-3, the lab's image, offline, with its real config loader, webhook adapter, history write and session store. The gateway runner and the Telegram connection were made up.

- Both routes load and serve side by side. Each secret works on its own route (200, delivered) and gets 404 on the other, with nothing sent or stored.
- Hermes expands `${env:NAME}` in a route's `secret`. To get that text through Terraform and Nomad, `config.yaml` must say `$$${env:NAME}` (three dollars), with no change to `services.tf`. `${env:NAME}` fails in Terraform and `$${env:NAME}` fails in Nomad's parser.
- A delivery on the second route left the chat's history in `state.db` empty. The same on the first route added one `user` message, so the check can fail. The stubs for a model run were never called.
- 1500 characters with braces, quotes, newlines and Markdown reach the Telegram adapter unchanged. It sends them as one MarkdownV2 message, so Markdown is shown as formatting and links are live. 5000 characters became two messages.
- Trap: with NAME unset, the webhook starts and the secret is the literal text `${env:NAME}`, which is in git. With NAME empty, the webhook does not start, which also stops the maintainer's route.

Limits: Nomad only parsed a small job with the same template block. No Nomad client rendered it. Not covered: the real Telegram, Vault and agentgateway.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r2.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r2/drive_r2.py`, which the command used
- `files/check.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r2/check.py`, which the command used
