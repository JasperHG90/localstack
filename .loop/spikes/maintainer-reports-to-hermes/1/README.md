---
type: spike
title: Spike maintainer-reports-to-hermes/1
description: Does Hermes's webhook, in the lab's image, deliver a signed report to Telegram and the chat's history without running a model, and refuse anything unsigned?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T08:11:43+00:00'
slug: maintainer-reports-to-hermes
n: 1
outcome_written: true
---

# Spike maintainer-reports-to-hermes/1

Does Hermes's webhook, in the lab's image, deliver a signed report to Telegram and the chat's history without running a model, and refuse anything unsigned?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/report-spike/run.sh
```

## Outcome

Hermes 0.23.4-3, the image the lab runs, offline. Its real webhook adapter and config loader, with a made-up Telegram adapter and a stub in place of the write to the chat's history.

- The route loads from config.yaml and its secret from WEBHOOK_SECRET.
- A signed POST answers 200. The text goes to the Telegram home channel and to the history call, there as a user's turn. No model ran. Braces in the text are not filled in again.
- A wrong signature, none, or one of 15 minutes ago answers 404 and delivers nothing.
- A delivery that Telegram refuses answers 502, so the sender can try again. The same request id a second time answers 200 `duplicate` and delivers nothing.

Left out: the real Telegram, the real write to the history, and agentgateway in front, which the check after the deploy covers. Not tested: whether a retry with the id of a failed delivery counts as a duplicate. Settles the risk. The text has the operator's authority in the chat, so it must hold nothing a model wrote.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/report-spike/run.sh`, which the command used
- `files/check.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/report-spike/check.py`, which the command used
- `files/config.yaml`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/report-spike/home/config.yaml`, which the command used
