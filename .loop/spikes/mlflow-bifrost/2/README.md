---
type: spike
title: Spike mlflow-bifrost/2
description: can Terraform create, read, update and delete MLflow 3.18 AI Gateway secrets, model definitions and endpoints over REST behind mlflow-oidc-auth 11.5.0 with a Vault identity-token bearer (no stored password), and does a duplicate create fail cleanly?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:47:57+00:00'
slug: mlflow-bifrost
n: 2
outcome_written: true
---

# Spike mlflow-bifrost/2

can Terraform create, read, update and delete MLflow 3.18 AI Gateway secrets, model definitions and endpoints over REST behind mlflow-oidc-auth 11.5.0 with a Vault identity-token bearer (no stored password), and does a duplicate create fail cleanly?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb2/spike.sh
```

## Outcome

Same script and same result as spike:mlflow-bifrost/3 (exit 0, all gates passed). The only difference is that this run's server-log extract was cut at 40 lines, so it shows the Detect Issues job failing but not the job worker's 401. Cite /3, which keeps that 401.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb2/spike.sh`, which the command used
