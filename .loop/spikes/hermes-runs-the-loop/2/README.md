---
type: spike
title: Spike hermes-runs-the-loop/2
description: Do the Hermes plugin's five loopctl 4.4.1 checks, run over ssh before each shell command, work and answer well within 25 seconds in our sandbox image under gVisor?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:01:36+00:00'
slug: hermes-runs-the-loop
n: 2
outcome_written: false
---

# Spike hermes-runs-the-loop/2

Do the Hermes plugin's five loopctl 4.4.1 checks, run over ssh before each shell command, work and answer well within 25 seconds in our sandbox image under gVisor?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/133574640528/scratchpad/spike-r1/run.py compiled nocompile
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/run.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/probe.py`, which the command used
- `files/prepare.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/prepare.py`, which the command used
- `files/Dockerfile`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r1/Dockerfile`, which the command used
