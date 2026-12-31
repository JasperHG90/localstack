---
type: spike
title: Spike hermes-sends-mail/2
description: In Hermes 1.1.2 without any plugin, does approvals.tools deny keep the model from a sending tool, directly and through tool_call, while a plugin can still run it?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:43:03+00:00'
slug: hermes-sends-mail
n: 2
outcome_written: true
---

# Spike hermes-sends-mail/2

In Hermes 1.1.2 without any plugin, does approvals.tools deny keep the model from a sending tool, directly and through tool_call, while a plugin can still run it?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/deny-spike.sh
```

## Outcome

Ran Hermes 1.1.2's own code on the Mac, in an empty home, without any plugin, with a stand-in tool that only counts.

- With `allow`, the model's direct call and its call through `tool_call` both send. This shows that the harness reaches the tool.
- With `deny`, Hermes blocks both calls and names the rule. The registry call that a plugin's `dispatch_tool` makes still sends.

This settles R3 when the rule is in the configuration before the server has the tool. The check covers `approvals.mode: off`, which this Hermes uses.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/deny-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/deny-spike.sh`, which the command used
- `files/deny-spike.py`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/deny-spike.py`, which the command used
