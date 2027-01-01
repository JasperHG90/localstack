---
type: spike
title: Spike hermes-jev-approvals/6
description: With HERMES_YOLO_MODE gone and approvals.mode smart, do Hermes 1.1.2's scheduled jobs, webhooks, second profiles and background results still run risky commands at once, and can an A2A caller answer the question itself?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:11:57+00:00'
slug: hermes-jev-approvals
n: 6
outcome_written: false
---

# Spike hermes-jev-approvals/6

With HERMES_YOLO_MODE gone and approvals.mode smart, do Hermes 1.1.2's scheduled jobs, webhooks, second profiles and background results still run risky commands at once, and can an A2A caller answer the question itself?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python 3.12 python $D/jev-spike-hermes/drive/r4.py $V $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r4.py`, which the command used
- `files/fakes.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/fakes.py`, which the command used
- `files/ssh`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/shim/ssh`, which the command used
