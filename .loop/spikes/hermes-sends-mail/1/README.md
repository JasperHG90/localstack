---
type: spike
title: Spike hermes-sends-mail/1
description: In Hermes 1.1.2, does only the operator's tap reach a plugin's Telegram button, does a pre_tool_call block keep the model from a sending tool (also through tool_call), and can the plugin still call that tool itself?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:35:14+00:00'
slug: hermes-sends-mail
n: 1
outcome_written: true
---

# Spike hermes-sends-mail/1

In Hermes 1.1.2, does only the operator's tap reach a plugin's Telegram button, does a pre_tool_call block keep the model from a sending tool (also through tool_call), and can the plugin still call that tool itself?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/mail-spike.sh
```

## Outcome

Ran Hermes 1.1.2's own code on the Mac, in an empty home, with a stand-in tool that only counts.

- R1, who can tap: a tap by the one allowed user reaches the plugin. A tap by anyone else is refused by Hermes before the plugin sees it. After the plugin is gone, a button answers that it is no longer available.
- R2, other ways to the sending tool: a `pre_tool_call` hook that blocks it stops a direct call and a call through `tool_call`. The plugin itself can still run the tool, outside a turn of the model.

Not covered: the check used Telegram's real rule on a stand-in adapter, no card was posted, and no mail was sent. Posting a card and one real mail to the operator belong to O1's check on the Mac.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/mail-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mail-spike.sh`, which the command used
- `files/mail-spike.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/mail-spike.py`, which the command used
