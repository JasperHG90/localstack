---
type: spike
title: Spike hermes-forage/1
description: Does Chromium in forage's image 1.4.5 run under gVisor with all capabilities dropped and Docker's default /dev/shm, for a search and a browser-rendered page?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:16:10+00:00'
slug: hermes-forage
n: 1
outcome_written: false
---

# Spike hermes-forage/1

Does Chromium in forage's image 1.4.5 run under gVisor with all capabilities dropped and Docker's default /dev/shm, for a search and a browser-rendered page?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r1.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r1.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r1.py`, which the command used
