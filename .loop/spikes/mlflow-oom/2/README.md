---
type: spike
title: Spike mlflow-oom/2
description: does mlflow server 3.18.0 boot memory come mostly from its job runner (Huey consumers), and does turning down judge workers and periodic tasks bring it under 1536 MB?
tags:
- spike
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:38:39+00:00'
slug: mlflow-oom
n: 2
outcome_written: true
---

# Spike mlflow-oom/2

does mlflow server 3.18.0 boot memory come mostly from its job runner (Huey consumers), and does turning down judge workers and periodic tasks bring it under 1536 MB?

The command exited 1:

```
uv run python /tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure.py
```

## Outcome

Broken run: the /proc probe matched its own `sh -c` process, whose multi-line cmdline split output lines, so the script crashed parsing before printing any numbers.
Shows nothing about risk 2. Superseded by the next run with the probe fixed.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure.py`: a copy of `/tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure.py`, which the command used
