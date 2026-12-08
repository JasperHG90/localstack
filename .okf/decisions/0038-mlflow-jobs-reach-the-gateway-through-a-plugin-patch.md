---
type: decision
title: "ADR 0038: MLflow jobs reach the gateway through a plugin patch"
description: "A 30-line mlflow-oidc-auth patch accepts MLflow's internal gateway token on /gateway/ only, and a terraform_data script with a vault-read bearer makes the bifrost endpoint, rather than MLflow basic-auth, a Bifrost model alias, or a REST provider that keeps the token in state."
tags: [adr, decision, mlflow, bifrost, oidc, vault]
generated:
  by: process:kmctl/0.18.0
  at: 2026-11-30T14:31:03Z
status: deprecated
sources:
  - resource: "applications/mlflow/oidc-internal-gateway-token.patch"
  - resource: "applications/mlflow/Dockerfile.mlflow"
  - resource: "deployments/applications/services/mlflow.hcl"
  - resource: "deployments/applications/services.tf"
  - resource: "scripts/mlflow_gateway_endpoint.sh"
  - resource: "deployments/infrastructure/oidc.tf"
---

# ADR 0038: MLflow jobs reach the gateway through a plugin patch

## Context

MLflow's judge form and Detect Issues dialog take only an AI Gateway
endpoint, and none existed, so the operator saw "No results found". Loop
ticket `mlflow-bifrost` had worked around the dialog with a Bifrost routing
rule that sent the `mlflow` key's `gpt-5-mini` to DeepSeek, and left out an
endpoint: the jobs behind both forms call MLflow's own `/gateway/` with no
credential, and mlflow-oidc-auth answers 401 (`spike:mlflow-bifrost/3`).

MLflow already has a way in for those jobs, but only under its own
basic-auth app: it mints `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` and accepts it
as a Basic password. MLflow 3.18 also has no Terraform provider for gateway
objects, only a REST API.

## Decision

The image patches the plugin (`oidc-internal-gateway-token.patch`, 30
lines): on `/gateway/` only, it accepts Basic
`user:$_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN`, compared with
`hmac.compare_digest`, the check MLflow's basic-auth app makes. The token is
a `random_password` in Vault, and the jobs run as `terraform@mlflow.lab`
(`spike:mlflow-gateway-endpoint/1`).

`terraform_data.mlflow_gateway_endpoint` runs
`scripts/mlflow_gateway_endpoint.sh`, which mints a bearer from the
operator-only identity-token role `mlflow-terraform` with `vault read` and
makes the secret, model definition and endpoint `bifrost` over REST. That
bearer provisions `terraform@mlflow.lab`, the same user the jobs name, and
as creator it holds MANAGE on the endpoint (`spike:mlflow-gateway-endpoint/2`).

Rejected: MLflow's basic-auth app. It makes the token itself, but
[ADR 0037](/decisions/0037-mlflow-sign-in-uses-vault-oidc-through-mlflow-oidc-auth.md)
rejected it for sign-in, and nothing about that has changed.

Rejected: keeping the Bifrost alias. It served Detect Issues only through
an OpenAI catalog name and left the judge form with no model at all.

Rejected: a REST provider resource with the bearer read through
`data "vault_generic_secret"`. It works (`spike:mlflow-bifrost/3`) but keeps
the token in state, and `vault read` in a script does not.

## Consequences

- The image carries a patch to a community plugin. A plugin bump that moves
  the code it edits fails the build at the dry run, and the patch has to be
  rewritten or dropped if upstream adds the same check.
- Only the operator can run the applications root's apply for this
  resource, since only the operator entity may read `mlflow-terraform`.
- A change to the endpoint's settings, the Bifrost key or the KEK passphrase
  deletes the three objects and makes them again, so a grant made by hand on
  the endpoint goes with them.
- An endpoint made by hand in the UI does not work for judges or Detect
  Issues until `terraform@mlflow.lab` is granted USE on it.
- ADR 0037's note that no identity-token role mints the `mlflow` audience no
  longer holds: `mlflow-terraform` does.

## Corrections

- 2026-12-08: superseded by [ADR 0043](0043-retire-mlflow-openobserve-becomes-the-trace-store.md).
