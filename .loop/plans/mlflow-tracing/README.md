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
  own identity-token role is left for the first workload that needs it.

The old MLflow job (removed in fab7e538; its jobspec is in that commit's parent)
ran with no auth, which ROADMAP N4 lists as a live bypass. The new one must
not.

## Problems

- P1: No tracing backend runs, so SDK clients have nowhere to send LLM traces and the operator cannot look at them.
- P2: The last MLflow job answered every request with no credential, so bringing it back as it was would reopen that bypass.

## Goals

- G1: The operator can read LLM traces from their apps in a web UI, kept in Postgres.
- G2: Every MLflow route, trace ingest included, needs a credential tied to a Vault identity.

## Outcomes

### O1: MLflow 3 runs as a Nomad job with Postgres as its store and SeaweedFS for artifacts
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/database.tf`, `deployments/applications/secrets.tf`, `deployments/applications/storage.tf`, `deployments/applications/services.tf`, `new:deployments/applications/services/mlflow.hcl`, `deployments/infrastructure/services/backup-s3.hcl`
- checked by: `scripts/tf_validate.sh`, a plan that adds the job, database, role and bucket and nothing unrelated, and after apply the job's `/health` answering 200
- seen by: operator

### O2: MLflow answers only at mlflow.lab.orangecluster.nl, and every route needs a Vault-backed credential
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services/haproxy.hcl`, `deployments/applications/services/mlflow.hcl`
- checked by: after apply, unauthenticated GETs of the UI and an unauthenticated POST to `/v1/traces` both get 401, while a signed-in operator sees a trace an SDK client sent with a personal access token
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
