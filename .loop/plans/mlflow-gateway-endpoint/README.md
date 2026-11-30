---
type: plan
title: 'Plan: mlflow-gateway-endpoint'
description: Give MLflow a Bifrost gateway endpoint created from Terraform, and patch mlflow-oidc-auth so MLflow's own judge and Detect Issues jobs can call it, replacing the gpt-5-mini routing alias.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T13:58:36+00:00'
slug: mlflow-gateway-endpoint
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-gateway-endpoint

Relayed from: mlflow-bifrost, whose judges path does not exist in the UI: the judge form only takes a gateway endpoint.

## Intent

MLflow's judge form and Detect Issues dialog take a gateway endpoint, and
none exists, so the operator sees "No results found" and 0 providers.
mlflow-bifrost left out an endpoint because MLflow's own jobs call the
gateway with no credential and mlflow-oidc-auth answers 401
(spike:mlflow-bifrost/3). spike:mlflow-gateway-endpoint/1 fixed that with a
30-line patch to the plugin's `auth_middleware.py`: on `/gateway/` routes only
it accepts Basic `user:$_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN`, compared with
`hmac.compare_digest`, which is the check MLflow's own basic-auth app makes.

Change:

- Image (`deployments/applications/services/mlflow/`): apply that patch in
  `Dockerfile.mlflow` (dry-run first so a moved plugin fails the build), new
  tag `v3.18.0-2` in `deployments/applications/services.tf`.
- Job (`deployments/applications/services/mlflow.hcl`): from Vault, a random
  internal token as `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` and
  `MLFLOW_TRACKING_PASSWORD`, with `MLFLOW_TRACKING_USERNAME` naming the
  internal user; a random `MLFLOW_CRYPTO_KEK_PASSPHRASE`, so the stored Bifrost
  key is not under MLflow's public default; `MLFLOW_GATEWAY_URI` at
  `http://127.0.0.1:5050` and `127.0.0.1:5050` in `--allowed-hosts`, since jobs
  otherwise call `0.0.0.0:5050` and the host check refuses it; the two
  `MLFLOW_GATEWAY_API_BASE_*` variables that let an endpoint use Bifrost's
  private http address.
- Endpoint from Terraform: a `vault_identity_oidc_role` for audience `mlflow`
  in `deployments/infrastructure/oidc.tf`, readable by the operator, whose
  token MLflow provisions as a user on first use (spike:mlflow-bifrost/3); a
  `terraform_data` in `deployments/applications/services.tf` whose
  create-or-update and destroy scripts mint that token with `vault read` (so
  it never lands in state) and call MLflow's gateway REST API to create the
  secret (the `mlflow` Bifrost key), the model definition
  (`ollama/deepseek-v4.1-flash`, OpenAI provider, base URL Bifrost's `/v1`) and
  the endpoint `bifrost`. That provisioned user is also the internal user the
  jobs run as.
- Remove the `mlflow-detect-issues` routing rule from
  `deployments/applications/services/bifrost.hcl`; the endpoint replaces it.
- Docs: `docs/how-to/find-issues-in-mlflow-traces.md` picks the `bifrost`
  endpoint; `.okf/components/mlflow.md` and `.okf/components/bifrost.md`.

It worked when, after apply, the judge form's endpoint list and MLflow's AI
Gateway page show `bifrost`, a judge and a Detect Issues run on it both
finish, Bifrost logs their calls under the `mlflow` key on Ollama, and an
unauthenticated call to `/gateway/` still gets 401.

## Problems

- P1: MLflow's judge form and Detect Issues dialog offer no model, because no gateway endpoint exists and the plugin refuses MLflow's own gateway calls.

## Goals

- G1: Judges and Detect Issues started from MLflow's UI pick a Bifrost endpoint and run, configured from Terraform.

## Outcomes

### O1: A Terraform-made bifrost endpoint that MLflow's UI judges and Detect Issues can run on
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/mlflow/Dockerfile.mlflow`, `new:deployments/applications/services/mlflow/oidc-internal-gateway-token.patch`, `deployments/applications/services/mlflow/README.md`, `deployments/applications/services/mlflow.hcl`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/services/bifrost.hcl`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/identity.tf`, `new:scripts/mlflow_gateway_endpoint.sh`, `new:cli/tests/test_mlflow_gateway_endpoint_script.py`, `cli/tests/test_mlflow_tracing.py`, `cli/tests/test_bifrost_router.py`, `docs/how-to/find-issues-in-mlflow-traces.md`, `.okf/components/mlflow.md`, `.okf/components/bifrost.md`
- checked by: tests in `cli/tests/test_mlflow_tracing.py` on the patch, Dockerfile, job env and Terraform; the endpoint script run against a local MLflow; after apply a UI judge and Detect Issues run on `bifrost`
- seen by: operator

## Could invalidate this plan

- R1: A narrow plugin patch might not let MLflow's own gateway calls through while refusing outside ones. Settled by spike:mlflow-gateway-endpoint/1: with the token patch the judge job and Detect Issues go from 401 to 200 and reach the upstream, and all seven outside probes (no credential, forged X-Forwarded-For, wrong token, right token off /gateway/) stay 401.
- R2: The jobs' internal user is the Terraform-provisioned non-admin user, not an admin as in spike 1. Settled by spike:mlflow-gateway-endpoint/2: that user creates `bifrost` over REST, gets MANAGE on it as creator, and as the jobs' identity a UI judge and Detect Issues both reach the upstream and finish. The plugin checks USE on `/gateway/`, so an endpoint made by hand in the UI would not work for jobs without a grant. Before that user exists the jobs' gateway calls get 401 without crashing and work once Terraform provisions it, with no restart. Non-admin sign-ins do not see `bifrost`; the operator signs in as an admin (`OIDC_ADMIN_GROUP_NAME` names developer and admin), so this ticket adds no grant.
