---
type: spike
title: Spike mlflow-admin-claims/1
description: does a fresh sign-in turn an existing non-admin MLflow user into an admin once the provider has admin_source claims
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:00:13+00:00'
slug: mlflow-admin-claims
n: 1
outcome_written: true
---

# Spike mlflow-admin-claims/1

does a fresh sign-in turn an existing non-admin MLflow user into an admin once the provider has admin_source claims

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-ac/check.sh
```

## Outcome

## Outcome

Exit 0 against the shipped image ghcr.io/jasperhg90/mlflow:v3.18.0-2 (mlflow-oidc-auth 11.5.0). A provider not named `default` gets `admin_source` "none" unless its entry sets it (provider_registry.py), which is why no Vault sign-in became admin. Every sign-in calls `user_module.create_user(..., is_admin=is_admin)` with is_admin from `admin_from_claims` (routers/auth.py), and `create_user` calls `store.update_user(is_admin=...)` on an existing row (user.py). So once the `vault` provider sets `admin_source: claims`, a fresh sign-in by a developer or admin group member makes the existing user an admin.

## Settles risk 1

yes

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
