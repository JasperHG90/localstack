---
type: spike
title: Spike openobserve-evals-from-git/1
description: On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:16:44+00:00'
slug: openobserve-evals-from-git
n: 1
outcome_written: false
---

# Spike openobserve-evals-from-git/1

On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?

The command exited 1:

```
uv run --no-project python /tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py /tmp/claude-1000/s/490938932223/scratchpad/auth.cfg
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_adopt.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py`, which the command used
