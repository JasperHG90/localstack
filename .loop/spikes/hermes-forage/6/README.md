---
type: spike
title: Spike hermes-forage/6
description: Do five heavy pages rendered by forage's browser at once stay within 4 GB under gVisor, and do 4 searches and 2 pages, the load that was killed at 2 GB?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:46:54+00:00'
slug: hermes-forage
n: 6
outcome_written: false
---

# Spike hermes-forage/6

Do five heavy pages rendered by forage's browser at once stay within 4 GB under gVisor, and do 4 searches and 2 pages, the load that was killed at 2 GB?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py /tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2c.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/run.py`, which the command used
- `files/lib.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/lib.py`, which the command used
- `files/r2c.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-forage/r2c.py`, which the command used
