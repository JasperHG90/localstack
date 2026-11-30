---
type: plan
title: 'Plan: mlflow-tracing'
description: Run MLflow 3 for LLM tracing, with Postgres as its store, a backed-up SeaweedFS bucket for artifacts and Vault OIDC sign-in, behind the edge.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T19:44:11+00:00'
slug: mlflow-tracing
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-tracing

Relayed from: none

## Intent

Run MLflow 3 again, this time for its tracing, so apps that use the MLflow
SDK can send LLM traces to it and the operator can read them in its UI at
`mlflow.lab.orangecluster.nl`. It worked when a signed-in operator sees a
trace that an SDK client sent, and when a request with no credential gets a
401, from the UI routes and from the trace ingest route alike.

Operator decisions (2026-11-29):

- Postgres is the backend store: a new `mlflow` database and role in
  `deployments/applications/database.tf`, like `openviking`.
- No AI gateway. Bifrost already does that, and this ticket does not wire
  Bifrost's traces into MLflow either. Only SDK clients send traces.
- Run artifacts go to a new `mlflow` SeaweedFS bucket in
  `deployments/applications/storage.tf`, and the GCS backup copies it like the
  other durable buckets (`deployments/infrastructure/services/backup-s3.hcl`).
- Sign-in uses Vault OIDC through the community `mlflow-oidc-auth` plugin
  (11.5.0 on MLflow 3.18.0 in the spikes). It holds two providers in
  `AUTH_PROVIDERS`: `vault` for browser sign-in through the `lab` provider,
  and `vault-workload`, non-interactive, for identity-token bearers. Its
  `OIDC_SCOPE` is `openid email groups`, because Vault advertises no
  `profile`, and its group gate names real Vault groups. Vault issues no
  refresh token, so the client's `id_token_ttl` sets the session length. SDK
  clients use a plugin access token sent as basic auth. Wiring a workload's
  own identity-token role is left for the first workload that needs it; the
  `vault-workload` provider's audience is the literal `mlflow`, the
  `client_id` that role will carry, so the plugin starts before any role
  mints it. The browser client's redirect URI is the plugin's `/callback` on
  `https://mlflow.lab.orangecluster.nl`. orangepi4a is arm64, so the image
  carries the plugin and `psycopg2` built for arm64.
- The job runs on orangepi4a (operator, 2026-11-30), the node with the most
  unreserved memory (spike:mlflow-tracing/5), beside ov-dash.
- The job starts with `--app-name oidc-auth` from its first commit; there is
  no unauthenticated stage. Like ov-dash, its port answers only HAProxy on
  firebat, and HAProxy routes `mlflow.lab.orangecluster.nl` to it.
- The plugin keeps users, permissions, access tokens and sessions in its own
  store, which defaults to a SQLite file in the container
  (`OIDC_USERS_DB_URI`), and signs sessions with a `SECRET_KEY` that is random
  on each start. Both would vanish on a restart, taking every SDK access
  token with them. So the store is a second Postgres database,
  `mlflow_auth`, owned by the `mlflow` role, and `SECRET_KEY` is a
  `random_password` in Vault KV.

The old MLflow job (removed in fab7e538; its jobspec is in that commit's parent)
ran with no auth, which ROADMAP N4 lists as a live bypass. The new one must
not.

## Problems

- P1: No tracing backend runs, and the last MLflow job answered every request with no credential, so the operator has nowhere safe to send LLM traces and read them.

## Goals

- G1: The operator reads LLM traces from their apps in a web UI, kept in Postgres, and every route but /health, trace ingest included, needs a credential tied to a Vault identity.

## Outcomes

### O1: Postgres, Vault and SeaweedFS hold everything MLflow keeps, so a restart loses nothing
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `deployments/applications/storage.tf`, `deployments/infrastructure/services/backup-s3.hcl`
- checked by: `scripts/tf_validate.sh`, and a plan that adds the `mlflow` and `mlflow_auth` databases, the `mlflow` role, its credential and the plugin's `SECRET_KEY` in Vault KV, and the `mlflow` bucket and its backup entry, and nothing unrelated
- seen by: nobody

### O2: MLflow runs behind Vault OIDC at mlflow.lab.orangecluster.nl, and every route but /health needs a credential
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/applications/services.tf`, `new:deployments/applications/services/mlflow.hcl`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`
- checked by: a new `new:cli/tests/test_mlflow_tracing.py`, and after apply unauthenticated GETs of the UI and an unauthenticated POST to `/v1/traces` both get 401, while a signed-in operator sees a trace an SDK client sent with a plugin access token
- seen by: operator

### O3: A how-to and a decision record say how to send traces and why sign-in works the way it does
- kind: support
- goal: G1
- fixes: P1
- needs: O2
- touches: `new:docs/how-to/send-traces-to-mlflow.md`, `.okf/decisions/`, `.okf/components/`
- checked by: `cli/tests/test_how_to_skeleton.py` and `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: `mlflow-oidc-auth` might not accept Vault's tokens, because Vault has two issuers (identity tokens at `/v1/identity/oidc`, the `lab` provider at `/v1/identity/oidc/provider/lab`) and sign-in needs a `groups` claim from the `groups` scope in `deployments/infrastructure/oidc.tf`. Settled by spike:mlflow-tracing/1: the plugin's provider registry takes both issuers, picks the provider by exact `iss`, reads `groups` from the signed id_token and never verifies Vault's opaque access token. No live Vault login ran; the build's post-apply check covers that.
- R2: MLflow's OTLP ingest route `/v1/traces` might skip the auth layer. Settled by spike:mlflow-tracing/2 (basic-auth: unauthenticated POST gets 401, only `/health` is open) and spike:mlflow-tracing/3 (the plugin: unauthenticated POST gets 401, `/v1/traces` is not among its open prefixes).
- R3: No node might have room for MLflow (about 768 MB, 500 MHz). Settled by spike:mlflow-tracing/5: orangepi4a has 2024 MB and 9128 MHz unreserved, jetson-orin-nano 1027 MB; radxa, ubuntu and firebat do not fit.
