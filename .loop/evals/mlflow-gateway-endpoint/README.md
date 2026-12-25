---
type: eval
title: 'Eval: mlflow-gateway-endpoint'
description: 'Definition of done for mlflow-gateway-endpoint: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T14:17:17+00:00'
slug: mlflow-gateway-endpoint
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 461e8bb775f05c7a6b033b7cb730319041ac35b62a8d115e16452bc6cc597655
  at: '2026-11-30T14:17:17+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the MLflow image applies oidc-internal-gateway-token.patch (dry-run first, && between steps) and is tagged v3.18.0-2; the job takes the internal token, MLFLOW_TRACKING_PASSWORD and MLFLOW_CRYPTO_KEK_PASSPHRASE from Vault templates, names the internal user in MLFLOW_TRACKING_USERNAME, sets MLFLOW_GATEWAY_URI to http://127.0.0.1:5050 with 127.0.0.1:5050 in --allowed-hosts and both MLFLOW_GATEWAY_API_BASE_* variables; Terraform declares the mlflow identity-token role and a terraform_data that runs scripts/mlflow_gateway_endpoint.sh on create and destroy; the gpt-5-mini routing rule is gone
  Fails when: the patch is missing or not applied with a dry run in a single && RUN, the tag is not v3.18.0-2, any of the token, password or passphrase is a literal or in the env block, MLFLOW_GATEWAY_URI or the allowed host is missing, the identity role or terraform_data is missing, or bifrost.hcl still routes gpt-5-mini
- r2: scripts/mlflow_gateway_endpoint.sh creates the bifrost secret, model definition and endpoint when absent, updates them when present, deletes them on destroy, and never prints the token or the Bifrost key
  Fails when: against a fake MLflow gateway API, a second run creates duplicates or fails, a changed model is not updated, destroy leaves an object, or the token or key appears in its output
- r3: repo hooks and the CLI suite pass and the knowledge bundle stays consistent
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r4 (judgment): after pushing the image and applying the infrastructure then applications root, MLflow's AI Gateway page and the judge form's endpoint list show bifrost; a judge and a Detect Issues run on it finish with no SCORER_ERROR assessment; Bifrost logs their calls under the mlflow key on Ollama; an unauthenticated POST to /gateway/mlflow/v1/chat/completions still gets 401
  Fails when: bifrost is not listed, either run fails or leaves a SCORER_ERROR, Bifrost logs another key or provider, or the unauthenticated gateway call gets anything but 401
