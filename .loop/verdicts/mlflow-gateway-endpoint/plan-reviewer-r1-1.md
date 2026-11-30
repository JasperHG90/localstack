---
type: verdict
title: 'Verdict: mlflow-gateway-endpoint plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-gateway-endpoint: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T14:19:41+00:00'
slug: mlflow-gateway-endpoint
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. Spike evidence settles R1 and R2, and the
claims the plan rests on hold in the repo. The facts (P1, G1, O1) match the
prose, and one ticket is the right size.

## Checked

- R1: spike:mlflow-gateway-endpoint/1 passed all 11 gates on v3.18.0-1. The
  same 30-line patch took the judge and Detect Issues from 401 to 200, and all
  outside probes stayed 401. Settled.
- R2: spike:mlflow-gateway-endpoint/2 ran with the production group env
  (OIDC_GROUP_NAME and OIDC_ADMIN_GROUP_NAME both "developer,admin") and the
  literal template {"email":"terraform@mlflow.lab","groups":["developer"]}.
  The bearer user was provisioned non-admin, created `bifrost`, got MANAGE as
  its creator, and worked as the jobs' identity with MLFLOW_TRACKING_USERNAME
  set to the same email. Jobs did not crash before provisioning and needed no
  restart after it. Settled. The claims are literal, so any reader of the role
  mints the same user. "Readable by the operator" and "the internal user"
  therefore agree, as long as MLFLOW_TRACKING_USERNAME (applications root)
  matches the role template literal (infrastructure root). The r1 tests should
  assert that.
- Runner tools: the existing local-exec (`null_resource.bifrost_ready`)
  assumes `/bin/sh` and `curl`. The operator already runs the `vault` CLI from
  the justfile with an entity-bearing token, which minting needs. jq is not
  assumed anywhere yet.
- Operator-only ACL: `vault_policy.local_ov_sync` with a group of one on
  `vault_identity_entity.operator` (identity.tf:221-238) is a precedent that
  fits.
- Removing the gpt-5-mini rule: this is a Bifrost redeploy, and
  `bifrost_ready` is replaced, which the virtual keys only order on.
  test_bifrost_router.py still passes. test_mlflow_tracing.py:337-341 asserts
  the rule exists and must flip. Both files are in touches.
- Facts against prose: O1 is a behavior that ships alone, fixes P1 and needs
  nothing else. Its touches cover every file the prose changes, including
  secrets.tf (token, KEK) and identity.tf (ACL).

## Findings

None.

## Notes

Build-time items. Each one fails loudly on the first build or apply, or is a
one-line fix:

- `vault_identity_oidc_key.identity_tokens.allowed_client_ids`
  (infrastructure/oidc.tf:85) lists only openviking and seaweedfs. Vault
  refuses a role whose client_id the key does not allow, so add `mlflow`.
- The base image (Debian trixie) has neither `patch` nor `git`. The spike
  patched on the host and used COPY. Dockerfile.mlflow must install `patch`
  before the dry run.
- `nomad_job.mlflow` registers with detach=true, so the script can hit the
  old allocation. That allocation lacks MLFLOW_GATEWAY_API_BASE_* and refuses
  the http api_base (spike:mlflow-bifrost/3), so the apply fails loudly. Follow
  the bifrost precedent: set `detach = false` and make terraform_data depend on
  the job.
- Destroy provisioners see only `self`. Pass the Bifrost key through the
  provisioner `environment`, and put a hash of
  `bifrost_virtual_key.mlflow.value` in `triggers_replace` so a key rotation
  re-runs create-or-update.
- Removing the rule from config.json may leave it in the Postgres store
  (`split` source of truth, .okf/components/bifrost.md). It is inert: the
  endpoint sends `ollama/deepseek-v4.1-flash`, not `gpt-5-mini`.
