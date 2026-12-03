---
type: spike
title: Spike mlflow-oom/4
description: with the executor job engine (or job execution off), how much memory does mlflow server 3.18.0 boot to, and does the executor runner start cleanly and run a job in a subprocess?
tags:
- spike
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:49:09+00:00'
slug: mlflow-oom
n: 4
outcome_written: true
---

# Spike mlflow-oom/4

with the executor job engine (or job execution off), how much memory does mlflow server 3.18.0 boot to, and does the executor runner start cleanly and run a job in a subprocess?

The command exited 0:

```
uv run python /tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure2.py
```

## Outcome

Same image and method as spike:mlflow-oom/3 (arm64, sqlite, no oidc-auth plugin). (c) executor engine, periodic off, judge workers 1: 4 python processes, 713 MiB container, 734 MB PSS (an unrecorded dry run gave 741 MiB / 768 MB). (d) job execution off: 2 processes, 369 MiB container, 366 MB PSS.
In (c) the log shows "Started executor-backed job runner (default backend=local)" with no error or traceback. The runner still starts the Huey periodic-tasks consumer (177 MB PSS), because `_executor_runner.main()` calls `_launch_periodic_tasks_consumer()` without checking MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS.
A bogus invoke_scorer job submitted in (c) was claimed and run in one `_job_subproc_entry` subprocess, peak 202 MB PSS, then FAILED on scorer validation as expected.
For risk 2: the executor engine boots at about 730 MB and one running job adds about 200 MB. So 1536 MB has about 600 MB of room for several jobs at once, where the Huey default had about 70 MB. Limits: no plugin, sqlite, one failing job, a different machine than the Orange Pi.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure2.py`: a copy of `/tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure2.py`, which the command used
