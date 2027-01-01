---
type: spike
title: Spike hermes-jev-approvals/5
description: Which setting stops Hermes 1.1.2 from asking its chat model about a risky command when the decision endpoint of jev-approvals fails, so that the operator is asked?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:55:44+00:00'
slug: hermes-jev-approvals
n: 5
outcome_written: false
---

# Spike hermes-jev-approvals/5

Which setting stops Hermes 1.1.2 from asking its chat model about a risky command when the decision endpoint of jev-approvals fails, so that the operator is asked?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && python3 -I $D/jev-spike-hermes/drive/r3.py $V/venv/bin/python $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive chain chain0 chain10 hook'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r3.py`, which the command used
