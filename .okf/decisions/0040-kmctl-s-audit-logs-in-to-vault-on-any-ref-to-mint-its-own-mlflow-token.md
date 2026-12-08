---
type: decision
title: "ADR 0040: kmctl's audit logs in to Vault on any ref to mint its own MLflow token"
description: "kmctl's audit gets an any-ref Vault role that mints only a one-hour MLflow token, partly reversing ADR 0035."
tags: [decision]
generated:
  by: process:kmctl/1.0.0
  at: 2026-12-02T10:33:46Z
status: deprecated
sources:
  - resource: "deployments/infrastructure/machine_roles.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "deployments/infrastructure/variables.tf"
verified:
  - by: human:JasperHG90
    at: 2026-12-03T08:16:41Z
---

# ADR 0040: kmctl's audit logs in to Vault on any ref to mint its own MLflow token

## Context

kmctl's knowledge audit should send traces to MLflow, which takes a session,
an access token or a Vault identity token. The audit runs on pull request
refs, so under [ADR 0035](0035-lab-auth-can-join-the-tailnet-without-a-vault-login.md)
it had no Vault login.

## Decision

We chose a kmctl Vault role that matches any ref by glob, and whose only
policy mints a one-hour MLflow token for `kmctl-ci@mlflow.lab`, over an MLflow
access token in a GitHub secret, because that token expires within a year and
is rotated by hand.

Also rejected: an admin-made MLflow service account, group or experiment,
because only an admin can create the first two and a grant needs its target
to exist (spike:mlflow-kmctl-traces/4).

## Consequences

- `vault_ci_callers` gains `any_ref` and `mlflow_user`. Only kmctl's audit
  sets `any_ref`.
- Anyone who can push to kmctl gets a one-hour token for `kmctl-ci`. MLflow
  pins that user to kmctl's Vault entity. It can write the experiments it
  creates, such as `kmctl-audit`, and no one else's
  (spike:mlflow-kmctl-traces/5).
- Bifrost stays as ADR 0035 set it: the `kmctl-ci` key in a GitHub secret.

## Corrections

- 2026-12-08: superseded by [ADR 0043](0043-retire-mlflow-openobserve-becomes-the-trace-store.md).
