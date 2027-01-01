---
type: spike
title: Spike hermes-plan-buttons/1
description: Does real Hermes 1.1.2 deliver a tap on a button under a message that a plugin sent with Telegram's API itself?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T14:02:27+00:00'
slug: hermes-plan-buttons
n: 1
outcome_written: true
---

# Spike hermes-plan-buttons/1

Does real Hermes 1.1.2 deliver a tap on a button under a message that a plugin sent with Telegram's API itself?

The command exited 0:

```
cd /tmp/claude-1000/s/726457985712/scratchpad/spike-r1/src && ../venv/bin/python /tmp/claude-1000/s/726457985712/scratchpad/buttonspike.py
```

## Outcome

The risk does not hold. Hermes 1.1.2's own plugin loader, Telegram adapter and python-telegram-bot 22.8 delivered a tap under a message whose sender is the bot, with the chat, the person, the payload and the message id. Hermes matches a tap by the button's data only. A tap by a person whom the gateway does not let in never reached the plugin.

Every profile's copy of the plugin uses one store, `github_triage.db` in the main profile's folder, as the live triage already showed: the run in the profile `triage` wrote a draft that the command in the main profile posted.

Not tried: a tap on a phone. Only Telegram's servers were left out.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/buttonspike.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/buttonspike.py`, which the command used
