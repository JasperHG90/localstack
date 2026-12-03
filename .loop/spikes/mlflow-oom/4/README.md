---
type: spike
title: Spike mlflow-oom/4
description: with the executor job engine (or job execution off), how much memory does mlflow server 3.18.0 boot to, and does the executor runner start cleanly and run a job in a subprocess?
tags:
- spike
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:48:44+00:00'
slug: mlflow-oom
n: 4
outcome_written: false
---

# Spike mlflow-oom/4

with the executor job engine (or job execution off), how much memory does mlflow server 3.18.0 boot to, and does the executor runner start cleanly and run a job in a subprocess?

The command exited 0:

```
uv run python /tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure2.py
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-oom 4`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure2.py`: a copy of `/tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure2.py`, which the command used
