---
type: spike
title: Spike mlflow-tracing/3
description: does mlflow-oidc-auth (--app-name oidc-auth) reject unauthenticated POST /v1/traces (OTLP ingest) with 401?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T19:54:35+00:00'
slug: mlflow-tracing
n: 3
outcome_written: true
---

# Spike mlflow-tracing/3

does mlflow-oidc-auth (--app-name oidc-auth) reject unauthenticated POST /v1/traces (OTLP ingest) with 401?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2/check_oidc_auth.sh
```

## Outcome

On MLflow 3.18.0 with mlflow-oidc-auth 11.5.0 (`--app-name oidc-auth`, stub discovery doc on localhost, no real IdP), unauthenticated POST /v1/traces got 401 `{"detail":"Authentication required"}`; a wrong basic-auth password and a non-JWT bearer token got 401 too.
GET /, GET /version and the experiments API got 401; /health got 200; /metrics got 404.
Source agrees: the plugin mounts MLflow's FastAPI `otel_router` behind its ASGI AuthMiddleware, and its open list (`UNPROTECTED_PREFIXES` in middleware/route_path.py: /health, /login, /callback, /metrics, /docs, /static-files and similar) does not include /v1/traces.
This settles R2 for the plugin: ingest is not open. Limit: no valid Vault token was tried, so the authenticated path through the plugin is untested here (that is R1's question).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_oidc_auth.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r2/check_oidc_auth.sh`, which the command used
