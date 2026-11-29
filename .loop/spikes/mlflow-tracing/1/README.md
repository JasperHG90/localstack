---
type: spike
title: Spike mlflow-tracing/1
description: 'does mlflow-oidc-auth accept both Vault issuers: lab-provider browser sign-in with groups from the id_token, and identity-token bearers from /v1/identity/oidc?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T19:49:50+00:00'
slug: mlflow-tracing
n: 1
outcome_written: false
---

# Spike mlflow-tracing/1

does mlflow-oidc-auth accept both Vault issuers: lab-provider browser sign-in with groups from the id_token, and identity-token bearers from /v1/identity/oidc?

The command exited 0:

```
uv run --no-project -q --with mlflow-oidc-auth==11.5.0 python -I /home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r1/check_r1.py
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-tracing 1`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_r1.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r1/check_r1.py`, which the command used
