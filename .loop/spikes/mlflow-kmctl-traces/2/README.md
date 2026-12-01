---
type: spike
title: Spike mlflow-kmctl-traces/2
description: on the deployed MLflow image (v3.18.0-2, plugin 11.5.0), can kmctl's start_tracing() send traces to /v1/traces with a short-lived Vault identity token (vault-workload, audience mlflow, literal email kmctl-ci@mlflow.lab) as an external service account an admin created and granted EDIT on one experiment before any CI run, while other experiments, other Vault entities minting the same claims, expired tokens, token minting and the admin API stay refused?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:43:31+00:00'
slug: mlflow-kmctl-traces
n: 2
outcome_written: false
---

# Spike mlflow-kmctl-traces/2

on the deployed MLflow image (v3.18.0-2, plugin 11.5.0), can kmctl's start_tracing() send traces to /v1/traces with a short-lived Vault identity token (vault-workload, audience mlflow, literal email kmctl-ci@mlflow.lab) as an external service account an admin created and granted EDIT on one experiment before any CI run, while other experiments, other Vault entities minting the same claims, expired tokens, token minting and the admin API stay refused?

The command exited 0:

```
/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike2.sh
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-kmctl-traces 2`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike2.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike2.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
