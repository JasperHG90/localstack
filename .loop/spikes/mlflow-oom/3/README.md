---
type: spike
title: Spike mlflow-oom/3
description: does mlflow server 3.18.0 boot memory come mostly from its job runner (Huey consumers), and does turning down judge workers and periodic tasks bring it under 1536 MB?
tags:
- spike
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:41:53+00:00'
slug: mlflow-oom
n: 3
outcome_written: true
---

# Spike mlflow-oom/3

does mlflow server 3.18.0 boot memory come mostly from its job runner (Huey consumers), and does turning down judge workers and periodic tasks bring it under 1536 MB?

The command exited 0:

```
uv run python /tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure.py
```

## Outcome

On arm64 with the production image (no jobs queued, sqlite, no `--app-name oidc-auth`), defaults boot 11 python processes: 1.64 GiB container, 1680 MB PSS. The job runner (runner, 7 Huey consumers, 1 periodic consumer) holds 1403 MB of that (83%). Each process is about 160 MB, and `-w` sets threads, not processes.
This rules out the auth plugin or one large job as the main source at boot. A cold boot alone, with no job running, already passes the 768 MB cap.
With MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS=1 and periodic tasks off, memory falls only to 1.43 GiB container (1463 MB PSS). The 7 per-function consumers stay. That leaves about 70 MB under 1536 MB, before any job subprocess, the oidc-auth plugin or psycopg2 load.
Settles the source half of risk 2 (yes, the job runner). The cap half is not settled: 1536 MB fits only barely. MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false would remove about 1.2 GB, but was not measured.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure.py`: a copy of `/tmp/claude-1000/s/348648203568/scratchpad/spike-r2/measure.py`, which the command used
