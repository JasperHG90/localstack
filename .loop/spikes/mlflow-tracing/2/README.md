---
type: spike
title: Spike mlflow-tracing/2
description: does MLflow 3.x basic-auth reject unauthenticated POST /v1/traces (OTLP ingest) with 401?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T19:54:31+00:00'
slug: mlflow-tracing
n: 2
outcome_written: true
---

# Spike mlflow-tracing/2

does MLflow 3.x basic-auth reject unauthenticated POST /v1/traces (OTLP ingest) with 401?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2/check_auth.sh
```

## Outcome

On MLflow 3.18.0 with `--app-name basic-auth`, unauthenticated POST /v1/traces got 401 (body "You are not authenticated"), as did GET /, GET /version and GET /api/2.0/mlflow/experiments/search; a wrong password on /v1/traces also got 401.
With admin credentials, /v1/traces got 400 ("no spans found"), so auth passed and the OTLP handler ran; the experiments API got 200.
Only /health answers unauthenticated (200), so the Nomad health check can use /health but not /version.
This rules out basic-auth leaving OTLP ingest open and settles R2 for basic-auth; spike 3 covers the plugin.
Limit: 3.18.0 refuses the old default admin password `password1234` at startup (GHSA-gq3w-7jj3-x7gr), so the spike set its own; the deployment must set `admin_password` or MLFLOW_AUTH_ADMIN_PASSWORD.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_auth.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2/check_auth.sh`, which the command used
