---
type: component
title: MLflow, the LLM trace store
description: "MLflow 3 on orangepi4a keeps the LLM traces apps send it, behind Vault sign-in through the mlflow-oidc-auth plugin. Lists its three credentials, where each store lives (Postgres mlflow and mlflow_auth, the mlflow bucket, Vault KV), the resources in each root, apply order and the traps."
tags: [mlflow, tracing, llm, oidc, vault, orangepi4a, postgres, seaweedfs]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-11-30
sources:
  - id: mlflow-jobspec
    resource: deployments/applications/services/mlflow.hcl
  - id: app-services
    resource: deployments/applications/services.tf
  - id: app-secrets
    resource: deployments/applications/secrets.tf
  - id: app-database
    resource: deployments/applications/database.tf
  - id: app-storage
    resource: deployments/applications/storage.tf
  - id: infra-oidc
    resource: deployments/infrastructure/oidc.tf
  - id: infra-secrets
    resource: deployments/infrastructure/secrets.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: backup-s3
    resource: deployments/infrastructure/services/backup-s3.hcl
  - id: tests
    resource: cli/tests/test_mlflow_tracing.py
  - id: image
    resource: deployments/applications/services/mlflow/Dockerfile.mlflow
---

# MLflow, the LLM trace store

MLflow serves `https://mlflow.lab.orangecluster.nl`. Apps send it LLM traces
with the MLflow SDK, and the operator reads them in its UI. It runs MLflow
3.18.0 (`ghcr.io/mlflow/mlflow:v3.18.0`, multi-arch) on orangepi4a, port
5050, with `mlflow-oidc-auth` 11.5.0 as its auth app
([ADR 0037](/decisions/0037-mlflow-sign-in-uses-vault-oidc-through-mlflow-oidc-auth.md)).
The stock image has neither the plugin nor a Postgres driver, so the job
runs our own image, which adds `mlflow-oidc-auth`, `psycopg2-binary` and
`boto3` from a hash-locked set. No AI gateway runs here: Bifrost does that, and it sends no
traces to MLflow.

An earlier MLflow job ran on radxa with no auth until `fab7e538` removed it.
ROADMAP N4 lists that as a bypass, and this job exists in its place.

## Who gets in, and with what

The UI, the REST API and `/v1/traces` answer 401 without one of three
credentials (`spike:mlflow-tracing/3`). The plugin leaves open only
`/health`, its sign-in pages (`/login`, `/callback/*`, `/oidc/ui`), static
files, the API docs (`/docs`, `/redoc`, `/openapi.json`) and `/metrics`,
which MLflow does not serve here:

| Credential | Who | Checked by |
|---|---|---|
| Browser session | A person who signed in through Vault's `lab` provider | The plugin's `vault` provider. The session row is in `mlflow_auth`. |
| Plugin access token, sent as basic auth | SDK clients. The username is the person's email | The plugin's own token store in `mlflow_auth` |
| Vault identity token as a bearer | A workload, audience `mlflow` | The `vault-workload` provider. No role mints this audience yet |

Sign-in admits the `operators` assignment (`developer` and `admin`) at
Vault, and the plugin's `OIDC_GROUP_NAME` names the same two groups. Both
are also `OIDC_ADMIN_GROUP_NAME`, so everyone who gets in is an MLflow admin.
A session lasts as long as the access token Vault issued, eight hours
(`access_token_ttl` on `vault_identity_oidc_client.mlflow`), because Vault
issues no refresh token.

## Where it keeps things

Nothing lives on orangepi4a, so the alloc can restart or move and lose
nothing.

| What | Where | Backed up |
|---|---|---|
| Runs, experiments, traces | Postgres database `mlflow`, role `mlflow` | `backup-postgres` (pg_dumpall) |
| Plugin users, permissions, access tokens, sessions | Postgres database `mlflow_auth`, same role | `backup-postgres` |
| Artifacts | SeaweedFS bucket `mlflow`, writer `mlflow` | `backup-s3`, one of the six durable buckets |
| Session signing key | Vault KV `default/mlflow/config`, a `random_password` | No: rotating it signs everyone out once |
| Database credential | Vault KV `default/mlflow/db` | Rebuilt by Terraform |
| S3 key | Vault KV `default/mlflow/seaweedfs` | Rebuilt by Terraform |
| OIDC client id and secret | Vault KV `default/mlflow/oidc`, written by the infrastructure root | Rebuilt by Terraform |

All four KV paths are under `default/mlflow/`, the prefix the
`nomad-workloads` role grants job `mlflow`.

## Resources in each root

Applications root: `mlflow` in `local.roles` and the `mlflow` and
`mlflow_auth` entries in `local.databases` (`database.tf`), the `mlflow`
bucket in `local.buckets` and in `seaweedfs_durable_buckets` (`storage.tf`),
`vault_kv_secret_v2.mlflow_db_credentials`, `.mlflow_config`,
`random_password.mlflow_secret_key` and the `mlflow` entry of
`seaweedfs_credentials` (`secrets.tf`), and `nomad_job.mlflow` with its
`mlflow` firewall entry, port 5050 from HAProxy (192.168.2.30) only
(`services.tf`).

Infrastructure root: `vault_identity_oidc_client.mlflow` and its
`vault_identity_oidc_key_allowed_client_id`, appended to
`local.oidc_provider_client_ids` (`oidc.tf`),
`vault_kv_secret_v2.mlflow_oidc_client` (`secrets.tf`), the `mlflow` host
rule and backend in `services/haproxy.hcl`, and the `mlflow` lines in
`services/backup-s3.hcl` and `services/restore-s3.hcl`.

Apply the infrastructure root first. The job reads `default/mlflow/oidc` by
path, and until that secret exists its template never renders and the task
never starts.

## Model calls go through Bifrost

Judges and Detect Issues run on the server and call their model through
Bifrost: `OPENAI_BASE_URL` is Bifrost's `/v1`, and `OPENAI_API_KEY` is the
Ollama-only `mlflow` virtual key from `default/mlflow/bifrost`
(spike:mlflow-bifrost/1). A judge takes `openai:/ollama/<model>` as its
model. The Detect Issues dialog lists only OpenAI catalog names, so pick
`gpt-5-mini` there: Bifrost routes it to `ollama/deepseek-v4.1-flash`
([Bifrost](/components/bifrost.md)). There is no AI Gateway endpoint. One
behind mlflow-oidc-auth fails, because the Detect Issues job calls the gateway
with no credential and gets 401 (spike:mlflow-bifrost/3).

## Traps

- **The callback is `/callback/vault`.** The plugin gives every provider
  other than `default` its own callback path, and builds it from the
  forwarded host. The client's redirect URI must match it exactly.
- **The plugin trusts X-Forwarded-Proto only from HAProxy.** Without
  `TRUSTED_PROXIES = "192.168.2.30"` it builds an `http://` callback and Vault
  refuses it. HAProxy's `mlflow` backend sets the header.
- **MLflow refuses an unknown Host.** Its defaults admit only localhost and
  private addresses, so the command passes `--allowed-hosts` and
  `--cors-allowed-origins` with the edge hostname.
- **`vault-workload` logs a warning at start.** The plugin tries to register
  an OAuth client for every provider and cannot for one that is not
  interactive. It still validates that provider's bearer tokens.
- **One worker.** The plugin migrates `mlflow_auth` in each worker as it
  starts, with no lock, so more than one can race on a fresh database.
- **Access tokens outlive group membership.** Taking a person out of
  `developer` stops their next sign-in. A token they made works until it
  expires (one year at most) or is deleted in the plugin's UI.
- **Name the Postgres driver.** SQLAlchemy 2.1 maps a bare `postgresql://`
  to psycopg 3, which the image does not ship, so MLflow dies at start with
  `No module named 'psycopg'`. Both URIs say `postgresql+psycopg2://`.
- **The image is ours.** `deployments/applications/services/mlflow/`
  builds it from a hash-locked `requirements.txt`. The justfile pushes the
  tag `services.tf` names, so a bump goes in this order: change
  `mlflow_base_image` and `requirements.in`, set a new `mlflow_image` tag,
  then `just lock` and `just release`, then apply.

How to send traces: `docs/how-to/send-traces-to-mlflow.md`. Node:
[orangepi4a](/nodes/orangepi4a.md).

## Evidence

- loop ticket `mlflow-tracing`, its plan and spikes 1 to 5 under `.loop/`
- `spike:mlflow-tracing/1`: the plugin takes both Vault issuers
- `spike:mlflow-tracing/2` and `/3`: unauthenticated `/v1/traces` gets 401
  under basic-auth and under the plugin
- `spike:mlflow-tracing/5`: orangepi4a had 2024 MB and 9128 MHz unreserved
