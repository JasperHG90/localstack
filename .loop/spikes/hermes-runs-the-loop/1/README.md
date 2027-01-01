---
type: spike
title: Spike hermes-runs-the-loop/1
description: When two clones both move loop state, do loopctl 4.4.1's state push and state pull refuse, or can one silently overwrite the other's records?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:49:54+00:00'
slug: hermes-runs-the-loop
n: 1
outcome_written: false
---

# Spike hermes-runs-the-loop/1

When two clones both move loop state, do loopctl 4.4.1's state push and state pull refuse, or can one silently overwrite the other's records?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/133574640528/scratchpad/spike-r3/two_clones.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/two_clones.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r3/two_clones.py`, which the command used
