---
type: decision
title: "ADR 0037: MLflow sign-in uses Vault OIDC through mlflow-oidc-auth"
description: "MLflow runs the community mlflow-oidc-auth plugin with Vault as its identity provider, rather than MLflow basic-auth or no auth, so the UI, the REST API and trace ingest need a Vault-backed credential."
tags: [adr, decision, mlflow, oidc, vault, tracing]
generated:
  by: process:kmctl/0.18.0
  at: 2026-11-30T07:00:02Z
status: deprecated
sources:
  - resource: "deployments/applications/services/mlflow.hcl"
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/secrets.tf"
---

# ADR 0037: MLflow sign-in uses Vault OIDC through mlflow-oidc-auth

## Context

MLflow came back to the cluster for its LLM tracing (loop ticket
`mlflow-tracing`). The job removed in `fab7e538` ran with no auth at all, and
ROADMAP N4 lists it as a live bypass: anyone who reached it could read and
write every run. The new job must refuse a stranger on every route, trace
ingest at `/v1/traces` included, and it must not give the operator a
password that Vault does not hold. Every other browser service in the cluster
signs people in through Vault's `lab` OIDC provider.

The spikes checked both ways in. MLflow 3.18.0 with `--app-name basic-auth`
answers 401 on every route but `/health`, `/v1/traces` included
(`spike:mlflow-tracing/2`). The community plugin `mlflow-oidc-auth` 11.5.0
answers 401 on the UI, the REST API and `/v1/traces` too
(`spike:mlflow-tracing/3`), and it takes both of Vault's
issuers in one provider registry: the `lab` provider for browser sign-in and
the identity-token issuer for workload bearers. It picks the provider by the
token's exact `iss` and reads `groups` from the signed ID token
(`spike:mlflow-tracing/1`).

## Decision

MLflow starts with `--app-name oidc-auth` and two providers in its
`AUTH_PROVIDERS_FILE`: `vault` for browser sign-in through the `lab`
provider, and `vault-workload`, not interactive, for identity tokens minted
for the audience `mlflow`. The Vault client `mlflow` admits the `operators`
assignment (`developer` and `admin`), and the plugin's own group gate names
the same two groups. SDK clients send a plugin access token as basic auth.
The plugin keeps its users, tokens and sessions in a Postgres database of
its own, `mlflow_auth`, and its session key in Vault KV, so a restart signs
nobody out and loses no token.

Rejected: MLflow's built-in basic-auth. It closes every route just as well,
but it keeps its own users and passwords, so a person would hold a second
password that Vault cannot revoke and that has no second factor. It also
refuses to start on its old default admin password
(`spike:mlflow-tracing/2`), so the deployment would mint and guard one more
credential.

Rejected: no auth behind the edge, the shape of the old job. HAProxy has no
login of its own for this route, so that would reopen ROADMAP N4.

## Consequences

- The UI, the REST API and `/v1/traces` answer 401 without a session, an
  access token or a valid identity token. The plugin leaves `/health`, its
  sign-in pages, static files and the API docs open. The Nomad check uses `/health` for that reason.
- MLflow depends on a community plugin, baked with a hash-locked set into
  `ghcr.io/jasperhg90/mlflow` and pinned to 11.5.0. The plugin requires `mlflow>=3.16.0,<4`, so an upgrade of
  either has to be checked against the other.
- The browser callback is `/callback/vault`, not `/callback`: the plugin
  gives each provider other than `default` its own path, and the Vault
  client's redirect URI has to match it.
- A session ends when the access token Vault issued at sign-in expires, eight
  hours later, because Vault issues no refresh token. The client's
  `access_token_ttl` is the session length.
- Access tokens are the plugin's, checked against its own store. Taking a
  person out of `developer` stops their next sign-in, but a token they
  already made works until it expires or is deleted in the plugin's UI.
- No identity-token role mints the `mlflow` audience yet. The first workload
  that sends traces with its own Vault identity adds that role and allows the
  audience on the `identity-tokens` key in `deployments/infrastructure/oidc.tf`.

## Corrections

- 2026-12-08: superseded by [ADR 0043](0043-retire-mlflow-openobserve-becomes-the-trace-store.md).
