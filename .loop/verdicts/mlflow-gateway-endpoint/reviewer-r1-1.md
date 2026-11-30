---
type: verdict
title: 'Verdict: mlflow-gateway-endpoint reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-gateway-endpoint: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T15:01:45+00:00'
slug: mlflow-gateway-endpoint
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says, and I found nothing that blocks it. The
patch has no bypass when the server token is unset or empty, and it accepts
the token on `/gateway/` only. The script keeps the bearer and the Bifrost
key out of argv, logs and state. The destroy path uses only `self`. The
tests check each row's `fails_when`. I re-ran `loopctl gate stamp` and it is
green. There is one hardening note (f1), and it blocks nothing.

## Checked

- Gate stamp, re-run by me from the worktree: `pass gate pre_commit`,
  `pass gate cli_tests`, `pass eval-row r1` (43 passed), `pass eval-row r2`
  (9 passed, not skipped), `pass eval-row r3`. The result was `stamp green:
  35e84b6d6aa8da55e1034ace7baea932bf423faa3957b6b95b69dc1a5692004b`.
- Patch security: the patch matches spike 2's file byte for byte. I ran
  `_internal_gateway_user` inside the built `v3.18.0-2` image with the token
  unset, empty and set, against an empty password, a bare `:`, the right
  token on `/api/2.0/...`, `/gatewayx`, an empty username, garbage base64,
  and the `x-mlflow-authorization` header. Only the right token on a
  `/gateway/` path with a non-empty username returns a user. Unset or empty
  returns None every time. The compare is `hmac.compare_digest`. The plugin
  still checks that the user exists and is active, and it still checks USE
  on the endpoint (spike 2). The caller picks the username, so whoever holds
  the token can name any user, an admin included, on `/gateway/`. MLflow's
  basic-auth app works the same way (its own comment says "authenticates as
  any user on the gateway").
- Image: the Dockerfile installs `patch`, runs the dry run, patches, then
  purges. All steps are joined by `&&`. The `dpkg` package list is the same
  in `ghcr.io/mlflow/mlflow:v3.18.0` and `v3.18.0-2`, so `autoremove` took
  nothing from the base image. `just verify` asserts the patched function is
  there.
- Env names: `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN`,
  `MLFLOW_CRYPTO_KEK_PASSPHRASE`, `MLFLOW_GATEWAY_URI` and both
  `MLFLOW_GATEWAY_API_BASE_*` exist in the image's MLflow 3.18 source. The
  secrets render only through the `secrets/mlflow.env` template, never the
  env block.
- Script (`scripts/mlflow_gateway_endpoint.sh`): the token comes from
  `$(vault read)` and is written to a header file in a `mktemp -d` dir under
  `umask 077` with the builtin `printf`. curl reads it with `-H @file`. jq
  reads the key through `env.BIFROST_API_KEY`. Neither value reaches any
  argv. The trap deletes the work dir on exit. An `exit 1` inside a command
  substitution makes the assignment fail under `set -e`, so a failed list
  stops the run before any duplicate create. The tests cover that case, and
  a vault refusal, a 500, a second run, a model change, a key rotation and
  destroy order. Terraform hides create output because the environment
  holds a sensitive value. Destroy prints only names.
- Terraform: the destroy provisioner reads only `self.triggers_replace`.
  `triggers_replace` holds only hashes of the key and the KEK. The bearer
  and the key never enter state. `nomad_job.mlflow` references
  `vault_kv_secret_v2.mlflow_config.path`, so the KV write finishes before
  the job update. `kek_sha256` in task `meta` forces a new allocation, and
  `detach = false` waits for it before `terraform_data` runs.
  `allowed_client_ids` on `identity_tokens` now includes `mlflow`. The
  `lab` key's `vault_identity_oidc_key_allowed_client_id.mlflow` is a
  different key, so the two do not fight. The policy and the group of one
  follow the `local_ov_sync` precedent. The role literal `email` equals
  `MLFLOW_TRACKING_USERNAME`, and a test asserts that across both roots.
- Replace window: any trigger change destroys the three objects and then
  creates them. A judge started inside that window fails with a
  SCORER_ERROR, and a failed create leaves the resource tainted, so the next
  apply retries. A KEK change already restarts MLflow inside the same
  window. For a homelab where only the operator applies, I judge that
  acceptable. The services.tf comment and the ADR Consequences say so.
- Apply order and who can run it: the infrastructure root goes first (role,
  key, ACL), then the image push, then the applications root. Only the
  operator entity can mint `mlflow-terraform`. ADR 0038 states this, and no
  CI workflow applies either root.
- Eval rows: r1 tests assert each clause of its `fails_when` (one RUN with
  `&&` and dry run before the real patch, tag `-2`, secrets only in
  templates, loopback URI and allowed host, role, `terraform_data` with
  create and destroy, destroy without `bifrost_virtual_key`, no
  `gpt-5-mini`). The r2 fake server keeps real state and refuses duplicate
  creates, and the tests assert the token and the key are absent from
  output. r4 is judgment after apply and is not in this round.
- Docs: the how-to keeps the four-section skeleton, and every signed-in
  user is an admin (`OIDC_ADMIN_GROUP_NAME`), so all of them see `bifrost`.
  The component pages, the summary and draft ADR 0038 agree with the code.

## Findings

- f1 (hardening, non-blocking): MLflow strips
  `_MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN` from Assistant subprocess and tool
  envs (`mlflow/assistant/providers/_subprocess_stream.py`,
  `_SERVER_INTERNAL_SECRETS`). This job sets `MLFLOW_TRACKING_PASSWORD` to
  the same value, and MLflow does not strip that name. The jobs need it
  (spike 1), so the fix is a written trade-off: one sentence in ADR 0038's
  Consequences or the mlflow Traps saying not to enable
  `MLFLOW_ENABLE_REMOTE_ASSISTANT` without accounting for this.

## Notes

- The update branch of the script runs only after a partial or failed
  apply, because Terraform always replaces. It is harmless and tested.
- `triggers_replace.script` is a path relative to the root. Applies run
  from `deployments/applications`, as the README says, so it resolves.
