---
type: spike
title: Spike hermes-guard-automatic-turns/1
description: In Hermes 1.1.2, can a pre_tool_call hook tell a turn the operator typed in Telegram from one Hermes started by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:28:48+00:00'
slug: hermes-guard-automatic-turns
n: 1
outcome_written: true
---

# Spike hermes-guard-automatic-turns/1

In Hermes 1.1.2, can a pre_tool_call hook tell a turn the operator typed in Telegram from one Hermes started by itself, by _SESSION_TURN_EVENT with internal and inherit_channel_pin off?

The command exited 1:

```
unshare -rn sh -c 'ip link set lo up; exec unshare -U --map-user=1000 --map-group=1000 python3 -u /tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py /var/tmp/guard-spike.zyQACg/src /var/tmp/guard-spike.zyQACg/venv/bin/python'
```

## Outcome

Replaced by spike 2, which ran the same check with right names. The exit 1 comes from the probe's own labels, not from Hermes.

The probe named the first turn after each restart "resumed", but Hermes started no turn by itself. So it gave that name to the next typed message or `/loop` tick. It also counted the round after `/goal resume` as the first round of a `/goal`. All three lines marked WRONG are these mistakes. The list of every call, above the summary, is right and agrees with spike 2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/guard_turns.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/guard-spike/guard_turns.py`, which the command used
