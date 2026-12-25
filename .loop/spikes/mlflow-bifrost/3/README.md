---
type: spike
title: Spike mlflow-bifrost/3
description: can Terraform create, read, update and delete MLflow 3.18 AI Gateway secrets, model definitions and endpoints over REST behind mlflow-oidc-auth 11.5.0 with a Vault identity-token bearer (no stored password), and does a duplicate create fail cleanly?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T11:47:55+00:00'
slug: mlflow-bifrost
n: 3
outcome_written: true
---

# Spike mlflow-bifrost/3

can Terraform create, read, update and delete MLflow 3.18 AI Gateway secrets, model definitions and endpoints over REST behind mlflow-oidc-auth 11.5.0 with a Vault identity-token bearer (no stored password), and does a duplicate create fail cleanly?

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb2/spike.sh
```

## Outcome

Yes for the objects, all 25 gates passed against a local dev Vault (2.1.0) and `ghcr.io/jasperhg90/mlflow:v3.18.0-1`. The vault 5.3.0 provider read `identity/oidc/token/mlflow-terraform` through `data "vault_generic_secret"` as a userpass entity (it needs `auth/token/create` for its child token). The token also lands in state. MLflow took it on the `vault-workload` provider, and `OIDC_PROVISION_ON_BEARER_AUTH=true` created the user `terraform@mlflow.lab` (non-admin, bound to the entity's `sub`) on first use. No admin and no password were needed: gateway creates are open to any user, and the creator gets MANAGE.
That user created, listed, updated and deleted the secret, model definition and endpoint `bifrost` (openai, `api_base` http://192.168.2.50:8080/v1, `ollama/deepseek-v4.1-flash`), then recreated them under the same names. A duplicate create returns HTTP 400: `RESOURCE_ALREADY_EXISTS` for a secret or model definition, and `BAD_REQUEST` with a raw IntegrityError for an endpoint. Only one copy is kept. `endpoints/get?name=` works, but a missing name returns 403, not 404, so detect absence from `*/list`. An admin's `endpoints/list` (also on ajax-api) shows `bifrost`, a non-admin's does not, and a bearer call through an endpoint reached the upstream with the model unchanged.
Two limits found. MLflow refuses an http or private `api_base` unless `MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES=http,https` and `MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS=true` are set. More serious: Detect Issues on `endpoint_name` failed. Its job worker calls `/gateway/mlflow/v1/chat/completions` with no credential, and oidc-auth answers 401 (`Failed to invoke judge model: Authentication required`). So `gateway:/bifrost` does not work for server-side judges behind this plugin.
This settles R2 as worded. It does not save the Gateway fallback for Detect Issues or UI judges, which needs its own risk. Not tested: Mastercard/restapi and the live cluster.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-mb2/spike.sh`, which the command used
