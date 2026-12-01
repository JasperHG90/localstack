---
type: spike
title: Spike mlflow-kmctl-traces/1
description: on the deployed MLflow image (v3.18.0-2, mlflow-oidc-auth 11.5.0) with the live auth env, can an admin create an internal, non-admin service account kmctl-ci with an access token and EDIT on one experiment, so kmctl's own start_tracing() lands a PydanticAI run's traces there over OTLP with only OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS set, while the token cannot reach other experiments, mint tokens or use the admin API?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:25:35+00:00'
slug: mlflow-kmctl-traces
n: 1
outcome_written: false
---

# Spike mlflow-kmctl-traces/1

on the deployed MLflow image (v3.18.0-2, mlflow-oidc-auth 11.5.0) with the live auth env, can an admin create an internal, non-admin service account kmctl-ci with an access token and EDIT on one experiment, so kmctl's own start_tracing() lands a PydanticAI run's traces there over OTLP with only OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS set, while the token cannot reach other experiments, mint tokens or use the admin API?

The command exited 0:

```
/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike.sh
```

## Outcome

Not written yet: `loopctl plan spike-note mlflow-kmctl-traces 1`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
