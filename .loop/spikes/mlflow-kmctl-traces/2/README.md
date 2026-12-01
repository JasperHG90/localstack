---
type: spike
title: Spike mlflow-kmctl-traces/2
description: on the deployed MLflow image (v3.18.0-2, plugin 11.5.0), can kmctl's start_tracing() send traces to /v1/traces with a short-lived Vault identity token (vault-workload, audience mlflow, literal email kmctl-ci@mlflow.lab) as an external service account an admin created and granted EDIT on one experiment before any CI run, while other experiments, other Vault entities minting the same claims, expired tokens, token minting and the admin API stay refused?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:44:20+00:00'
slug: mlflow-kmctl-traces
n: 2
outcome_written: true
---

# Spike mlflow-kmctl-traces/2

on the deployed MLflow image (v3.18.0-2, plugin 11.5.0), can kmctl's start_tracing() send traces to /v1/traces with a short-lived Vault identity token (vault-workload, audience mlflow, literal email kmctl-ci@mlflow.lab) as an external service account an admin created and granted EDIT on one experiment before any CI run, while other experiments, other Vault entities minting the same claims, expired tokens, token minting and the admin API stay refused?

The command exited 0:

```
/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike2.sh
```

## Outcome

Yes, all 10 gates passed on `ghcr.io/jasperhg90/mlflow:v3.18.0-2` (plugin 11.5.0) with the live auth env and the `vault-workload` provider. An admin bearer created `kmctl-ci@mlflow.lab` as an external service account (`service_account_source: vault-workload`) and granted it `EDIT` on `kmctl-audit` before any CI call. The CI entity minted an identity token from a role whose claims are literals (`email: kmctl-ci@mlflow.lab`, `groups: [developer]`). kmctl's own `start_tracing()` (kmctl main b1da427), set only by `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<jwt>,x-mlflow-experiment-id=<id>`, landed an `invoke_agent` trace. The first token bound the account to the CI entity's `sub`. A new login of the same entity, as the next run is, works too.
Refused: an experiment without a grant (403, nothing stored) and an expired token (401). The same role minted by ANOTHER Vault entity, with the same email claim and a different `sub`, got 401 "bound to another subject of its provider", so the subject pin is a second gate behind the Vault ACL. On REST the token signs in as `kmctl-ci@mlflow.lab` with `is_admin: false`. It gets 403 reading another experiment, minting an access token, using the admin user API and granting itself.
As in spike 1, the token CAN create experiments (200). The header is fixed for the process, so the token's ttl must outlast the run (the audit's timeout is 40m). Not tested: the live cluster, Postgres, or a real jwt-github entity. Spike 3 shows one entity per repository across refs, which is what the subject pin needs.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike2.sh`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/spike2.sh`, which the command used
- `files/agent.py`: a copy of `/tmp/claude-1000/-home-vscode-workspace-deployments-infrastructure/e73056cf-131e-4312-9c43-bfedf0340ec1/scratchpad/spike-kt/agent.py`, which the command used
