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
  - id: infra-machine-roles
    resource: deployments/infrastructure/machine_roles.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: backup-s3
    resource: deployments/infrastructure/services/backup-s3.hcl
  - id: tests
    resource: cli/tests/test_mlflow_tracing.py
  - id: image
    resource: deployments/applications/services/mlflow/Dockerfile.mlflow
  - id: plugin-patch
    resource: deployments/applications/services/mlflow/oidc-internal-gateway-token.patch
  - id: gateway-script
    resource: scripts/mlflow_gateway_endpoint.sh
  - id: infra-identity
    resource: deployments/infrastructure/identity.tf
---

# MLflow, the LLM trace store

MLflow serves `https://mlflow.lab.orangecluster.nl`. Apps send it LLM traces
with the MLflow SDK, and the operator reads them in its UI. It runs MLflow
3.18.0 (`ghcr.io/mlflow/mlflow:v3.18.0`, multi-arch) on orangepi4a, port
5050, with `mlflow-oidc-auth` 11.5.0 as its auth app
([ADR 0037](/decisions/0037-mlflow-sign-in-uses-vault-oidc-through-mlflow-oidc-auth.md)).
The stock image has neither the plugin nor a Postgres driver, so the job
runs our own image, which adds `mlflow-oidc-auth`, `psycopg2-binary` and
`boto3` from a hash-locked set, and patches the plugin so MLflow's own jobs
can call its AI Gateway. That gateway holds one endpoint, `bifrost`, which
forwards to Bifrost. Bifrost sends no traces to MLflow.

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
| Vault identity token as a bearer | A workload, audience `mlflow`. `mlflow-terraform` mints it for Terraform's gateway set-up, and `ci-mlflow-<key>` for each `vault_ci_callers` entry with `mlflow_user`, such as kmctl's knowledge audit | The `vault-workload` provider |
| Basic auth with the internal gateway token, on `/gateway/` only | MLflow's own judge and Detect Issues jobs, as `terraform@mlflow.lab` | The plugin patch |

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
| Internal gateway token and KEK passphrase | Vault KV `default/mlflow/config`, two `random_password`s | No: a new passphrase makes Terraform write the gateway secret again |
| Gateway secret, model definition and endpoint `bifrost` | Postgres database `mlflow`, the secret encrypted under the KEK | `backup-postgres` |
| Bifrost key | Vault KV `default/mlflow/bifrost` | Rebuilt by Terraform |
| Database credential | Vault KV `default/mlflow/db` | Rebuilt by Terraform |
| S3 key | Vault KV `default/mlflow/seaweedfs` | Rebuilt by Terraform |
| OIDC client id and secret | Vault KV `default/mlflow/oidc`, written by the infrastructure root | Rebuilt by Terraform |

All five KV paths are under `default/mlflow/`, the prefix the
`nomad-workloads` role grants job `mlflow`.

## Resources in each root

Applications root: `mlflow` in `local.roles` and the `mlflow` and
`mlflow_auth` entries in `local.databases` (`database.tf`), the `mlflow`
bucket in `local.buckets` and in `seaweedfs_durable_buckets` (`storage.tf`),
`vault_kv_secret_v2.mlflow_db_credentials`, `.mlflow_config`, `.mlflow_bifrost`,
`random_password.mlflow_secret_key`, `.mlflow_internal_gateway_token`,
`.mlflow_kek_passphrase` and the `mlflow` entry of `seaweedfs_credentials`
(`secrets.tf`), and `nomad_job.mlflow` with its `mlflow` firewall entry, port
5050 from HAProxy (192.168.2.30) only, `bifrost_virtual_key.mlflow` and
`terraform_data.mlflow_gateway_endpoint` (`services.tf`).

Infrastructure root: `vault_identity_oidc_client.mlflow` and its
`vault_identity_oidc_key_allowed_client_id`, appended to
`local.oidc_provider_client_ids` (`oidc.tf`),
`vault_identity_oidc_role.mlflow_terraform`, with `mlflow` in the
`identity_tokens` key's allowed client ids (`oidc.tf`), its read policy and
group of one, the operator (`identity.tf`),
`vault_identity_oidc_role.ci_mlflow` (`oidc.tf`) and `vault_policy.ci_mlflow`
(`machine_roles.tf`), one per CI caller with `mlflow_user`,
`vault_kv_secret_v2.mlflow_oidc_client` (`secrets.tf`), the `mlflow` host
rule and backend in `services/haproxy.hcl`, and the `mlflow` lines in
`services/backup-s3.hcl` and `services/restore-s3.hcl`.

Apply the infrastructure root first. The job reads `default/mlflow/oidc` by
path, and until that secret exists its template never renders and the task
never starts.

## Model calls go through Bifrost

Judges and Detect Issues started from the UI pick the AI Gateway endpoint
`bifrost`. Its model definition is `ollama/deepseek-v4.1-flash` on the OpenAI
provider, its base URL is Bifrost's `/v1`, and its secret holds the
Ollama-only `mlflow` virtual key. `terraform_data.mlflow_gateway_endpoint`
makes all three with `scripts/mlflow_gateway_endpoint.sh`, as the user
`terraform@mlflow.lab`: the script mints a bearer from the `mlflow-terraform`
role with `vault read`, so it never lands in state, and that first call
provisions the user, non-admin, with MANAGE on what it creates
(spike:mlflow-bifrost/3). Any change to the endpoint's settings, the key or the
KEK passphrase deletes the three objects and makes them again.

The judge and Detect Issues jobs call this server's `/gateway/` with no
credential of their own, and stock mlflow-oidc-auth answers 401. The image's
`oidc-internal-gateway-token.patch` accepts Basic
`user:$_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` on `/gateway/` only, compared in
constant time, which is the check MLflow's own basic-auth app makes
(spike:mlflow-gateway-endpoint/1). The jobs send `MLFLOW_TRACKING_USERNAME`,
`terraform@mlflow.lab`, with that token as `MLFLOW_TRACKING_PASSWORD`. The
plugin checks USE on the endpoint for that user like any other, so an
endpoint made by hand in the UI fails for jobs until that user is granted
it (spike:mlflow-gateway-endpoint/2). Until Terraform has provisioned the
user, the jobs get 401 and nothing crashes.

A judge can still name `openai:/ollama/<model>`: `OPENAI_BASE_URL` is
Bifrost's `/v1` and `OPENAI_API_KEY` is the same `mlflow` key
(spike:mlflow-bifrost/1).

## CI workflows trace with their own users

A `vault_ci_callers` entry with `mlflow_user` gets a one-hour identity token
whose claims are literals: that email and the group `developer`. The run's
first request makes the plugin create the user, non-admin, and bind it to
the calling Vault entity, so the same claims from another entity get 401.
The run finds its experiment by name or creates it, and the creator owns it.
Nobody sets anything up in MLflow (spike:mlflow-kmctl-traces/5). An admin
cannot grant a group ahead of time either: the plugin refuses a grant on a
group that does not exist yet, and only an admin or a member's first sign-in
creates one (spike:mlflow-kmctl-traces/4). kmctl's knowledge audit is the
first such caller ([ADR 0040](/decisions/0040-kmctl-s-audit-logs-in-to-vault-on-any-ref-to-mint-its-own-mlflow-token.md)).

## Traps

- **Admin comes from the provider's `admin_source`.** mlflow-oidc-auth grants
  admin from group claims only for a provider with `admin_source: claims`,
  and defaults every provider not named `default` to `none`. The `vault`
  provider sets it; `vault-workload` must not, because Terraform's token
  carries the `developer` group.
- **`MLFLOW_TRACKING_PASSWORD` is the internal gateway token.** It lets
  MLflow's jobs act as any user on `/gateway/`. MLflow strips
  `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` from the environment its Assistant
  hands to subprocesses, but not this name. Leave
  `MLFLOW_ENABLE_REMOTE_ASSISTANT` unset, or those commands get the token.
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
- **Jobs run on the executor engine, one of each type at a time.** MLflow's
  default Huey engine starts a consumer process per job type, 1.64 GiB before
  any job runs, and OOM-looped the task at 768 MB on 2026-12-03. The executor
  engine boots at about 730 MB and each job is a subprocess of about 200 MB
  (spike:mlflow-oom/3, /4). `MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS`,
  `MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS` and
  `MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS` hold each type to one,
  but types can overlap, so 1536 MB holds about three jobs at once. Unfinished
  jobs run again at every boot, so a job that OOMs the task loops it.
- **One worker.** The plugin migrates `mlflow_auth` in each worker as it
  starts, with no lock, so more than one can race on a fresh database.
- **Access tokens outlive group membership.** Taking a person out of
  `developer` stops their next sign-in. A token they made works until it
  expires (one year at most) or is deleted in the plugin's UI.
- **Name the Postgres driver.** SQLAlchemy 2.1 maps a bare `postgresql://`
  to psycopg 3, which the image does not ship, so MLflow dies at start with
  `No module named 'psycopg'`. Both URIs say `postgresql+psycopg2://`.
- **Jobs call the gateway on loopback.** They default to `0.0.0.0:5050`,
  which `--allowed-hosts` refuses, so `MLFLOW_GATEWAY_URI` is
  `http://127.0.0.1:5050` and `--allowed-hosts` names that too. MLflow also
  refuses an http or private-address `api_base` unless
  `MLFLOW_GATEWAY_API_BASE_ALLOWED_SCHEMES` and
  `MLFLOW_GATEWAY_API_BASE_ALLOW_PRIVATE_IPS` allow it.
- **The identity pin needs two providers.** With one provider in
  `auth-providers.json` the plugin skips the identity check and accepts any
  bearer whose email claim names a user (spike:mlflow-kmctl-traces/4). Keep
  `vault` beside `vault-workload`.
- **A bearer must carry `developer` or `admin`.** Bearer provisioning applies
  `OIDC_GROUP_NAME` too, so a token with neither group gets 401. The plugin
  stores a `vault-workload` group as `vault-workload:<group>`, so it shares
  no grant with browser users.
- **A gateway get by a missing name answers 403**, not 404, so the script
  finds objects by listing them.
- **The image is ours.** `deployments/applications/services/mlflow/`
  builds it from a hash-locked `requirements.txt`. The justfile pushes the
  tag `services.tf` names, so a bump goes in this order: change
  `mlflow_base_image` and `requirements.in`, set a new `mlflow_image` tag,
  then `just lock` and `just release`, then apply. The plugin patch is
  applied after a dry run, so a plugin bump that moves its code fails the
  build.

How to send traces: `docs/how-to/send-traces-to-mlflow.md`, and from a
GitHub workflow `docs/how-to/trace-a-github-workflow-in-mlflow.md`. Node:
[orangepi4a](/nodes/orangepi4a.md).

## Evidence

- loop ticket `mlflow-tracing`, its plan and spikes 1 to 5 under `.loop/`
- `spike:mlflow-tracing/1`: the plugin takes both Vault issuers
- `spike:mlflow-tracing/2` and `/3`: unauthenticated `/v1/traces` gets 401
  under basic-auth and under the plugin
- `spike:mlflow-tracing/5`: orangepi4a had 2024 MB and 9128 MHz unreserved
- loop ticket `mlflow-oom`: `spike:mlflow-oom/1` (orangepi4a has room for
  1536 MB), `/3` (the Huey job runner holds 83% of boot memory) and `/4` (the
  executor engine boots at about 730 MB and runs a job in a subprocess)
- loop ticket `mlflow-gateway-endpoint`: `spike:mlflow-gateway-endpoint/1`
  (the patch lets the jobs through and keeps outside calls at 401) and `/2`
  (the Terraform-provisioned user creates the endpoint and is the jobs'
  identity); `spike:mlflow-bifrost/3` (the gateway REST API)
- loop ticket `mlflow-kmctl-traces`: `spike:mlflow-kmctl-traces/2` (a Vault
  bearer on `/v1/traces`), `/3` (the glob role), `/4` (no group grant before
  the group exists, and one provider skips the pin) and `/5` (a CI run creates and
  owns its experiment, pinned to its entity)
