---
type: spike
title: Spike mlflow-kmctl-traces/1
description: on the deployed MLflow image (v3.18.0-2, mlflow-oidc-auth 11.5.0) with the live auth env, can an admin create an internal, non-admin service account kmctl-ci with an access token and EDIT on one experiment, so kmctl's own start_tracing() lands a PydanticAI run's traces there over OTLP with only OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS set, while the token cannot reach other experiments, mint tokens or use the admin API?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:25:51+00:00'
slug: mlflow-kmctl-traces
n: 1
outcome_written: true
---

# Spike mlflow-kmctl-traces/1

on the deployed MLflow image (v3.18.0-2, mlflow-oidc-auth 11.5.0) with the live auth env, can an admin create an internal, non-admin service account kmctl-ci with an access token and EDIT on one experiment, so kmctl's own start_tracing() lands a PydanticAI run's traces there over OTLP with only OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS set, while the token cannot reach other experiments, mint tokens or use the admin API?

The command exited 0:

```
/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike.sh
```

## Outcome

Yes, all 12 gates passed on `ghcr.io/jasperhg90/mlflow:v3.18.0-2` (mlflow-oidc-auth 11.5.0) with the live auth env and no `DEFAULT_MLFLOW_PERMISSION`, so it defaults to `NO_PERMISSIONS`. An admin bearer created `kmctl-ci` with `POST /api/2.0/mlflow/users` (`is_service_account: true`). It came out non-admin with source `internal`, so it signs in only with tokens issued for it. `POST /api/2.0/mlflow/users/kmctl-ci/tokens` issued one, and `POST /api/2.0/mlflow/permissions/users/kmctl-ci/experiments/<id>` with `EDIT` granted it the one experiment. No Vault role or Terraform change is involved.
kmctl's own `start_tracing()` (kmctl main b1da427), set only by `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS=Authorization=Basic%20<b64 kmctl-ci:token>,x-mlflow-experiment-id=<id>`, landed an `invoke_agent` trace in that experiment. A raw space instead of `%20` also works.
Refused: export before the grant (403), to an experiment without a grant (403, nothing stored), with no experiment header (403), with a wrong token or none (401), and after `DELETE /users/kmctl-ci/tokens` (401). On REST, the token gets 403 reading the other experiment, minting a token by either route, the admin user API and granting itself.
Not refused: the token can CREATE an experiment (200), and it gets MANAGE on what it creates. A leaked copy can therefore make and fill its own experiments, but it cannot reach anyone else's. Bearer provisioning alone makes a non-admin user, so the admin was seeded, as the operator is after a browser sign-in. Not tested: the live cluster or Postgres.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
