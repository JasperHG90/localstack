---
type: spike
title: Spike hermes-morning-brief/7
description: Does one live run of morning-brief read the Mac's apps and send one message to the operator's Telegram only?
tags:
- spike
generated:
  by: process:loopctl/4.3.0
  at: '2027-01-01T11:59:24+00:00'
slug: hermes-morning-brief
n: 7
outcome_written: false
---

# Spike hermes-morning-brief/7

Does one live run of morning-brief read the Mac's apps and send one message to the operator's Telegram only?

The command exited 0:

```
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'python3 -' < /home/vscode/.cache/hermes-live/spk/brief_live.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/brief_live.py`: a copy of `/home/vscode/.cache/hermes-live/spk/brief_live.py`, which the command used
