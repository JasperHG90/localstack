---
type: spike
title: Spike hermes-guard-automatic-turns/2
description: In Hermes 1.1.2, can a pre_tool_call hook tell each kind of turn the operator types in Telegram from each kind Hermes starts by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:28:28+00:00'
slug: hermes-guard-automatic-turns
n: 2
outcome_written: false
---

# Spike hermes-guard-automatic-turns/2

In Hermes 1.1.2, can a pre_tool_call hook tell each kind of turn the operator types in Telegram from each kind Hermes starts by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?

The command exited 0:

```
unshare -rn sh -c 'ip link set lo up; exec unshare -U --map-user=1000 --map-group=1000 python3 -u /tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py /var/tmp/guard-spike.zyQACg/src /var/tmp/guard-spike.zyQACg/venv/bin/python'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guard_turns.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py`, which the command used
