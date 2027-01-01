---
type: spike
title: Spike hermes-jev-approvals/7
description: With a hook that forbids the fallback, does every failure of the decision endpoint, a 402 included, leave the risky command to the operator in Hermes 1.1.2?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:18:17+00:00'
slug: hermes-jev-approvals
n: 7
outcome_written: false
---

# Spike hermes-jev-approvals/7

With a hook that forbids the fallback, does every failure of the decision endpoint, a 402 included, leave the risky command to the operator in Hermes 1.1.2?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && python3 -I $D/jev-spike-hermes/drive/r3_all.py $V/venv/bin/python $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive hook'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_all.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r3_all.py`, which the command used
