---
type: verdict
title: 'Verdict: mlflow-tracing reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-tracing: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T07:18:42+00:00'
slug: mlflow-tracing
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change is sound, well tested and matches the plan, with one exception
that blocks. The plan says the image carries the plugin and Postgres driver.
The build instead pip-installs them from PyPI on every start, with the
plugin's dependencies unpinned, and the builder's list of deviations leaves
this out (f1). One docs claim, "every route but /health", is too broad (f2,
not blocking). Every other deviation the builder listed checks out against
the plugin's source.

## Checked

- Gates: `loopctl gate stamp` from the worktree reported pass on
  pre_commit, cli_tests and eval rows r1 to r4, and printed
  "stamp green: 397c5843c2ea7b421214be0692301c636650414c6cbcfcf23fcea7af7f7f5f74".
- r1: read `cli/tests/test_mlflow_tracing.py` in full. Its asserts cover
  every clause of `fails_when`. I mutation-tested it on a copy of the tree,
  never the worktree. Each of these broke at least one test: removing
  `--app-name oidc-auth`, adding `profile` to OIDC_SCOPE, a literal
  SECRET_KEY, pointing OIDC_USERS_DB_URI at `/mlflow`, a wrong workload
  audience, and a wrong HAProxy host.
- r2, r3 and r4 are commands only. They are green in the stamp above.
- Deviations, each checked against mlflow-oidc-auth 11.5.0 in the spike venv:
  - Callback `/callback/vault`: `test_provider_login.py` asserts
    `/callback/<id>` for providers other than `default`. Correct.
  - Session length: `_extract_session_expiry` in `routers/auth.py` prefers
    `expires_at`, which Authlib takes from `expires_in`, the access token
    lifetime. So `access_token_ttl` sets the session, and both TTLs are
    28800, under the `lab` key's 86400 verification_ttl. Correct.
  - Reusing `operators` leaves identity.tf untouched. The group names
    `developer` and `admin` match `vault_identity_group` names. Making
    everyone an MLflow admin is disclosed in the component page and the ADR.
    That is acceptable here and is the operator's call.
  - `--allowed-hosts`: MLflow's HostValidationMiddleware exempts `/health`,
    so the Consul check is not refused.
  - TRUSTED_PROXIES and the X-Forwarded headers fit `proxy_headers_middleware`.
    HAProxy on .30 is the only caller the firewall admits.
  - `OIDC_CLIENT_SECRET_VAULT` matches `oauth.py`'s
    `OIDC_CLIENT_SECRET_<ID>` naming.
  - One worker, port 5050, and no `mlflow` audience on identity-tokens: all
    are reasoned and documented.
  - Image `ghcr.io/mlflow/mlflow:v3.18.0` has an arm64 manifest.
    psycopg2-binary 2.9.13 has aarch64 wheels, and boto3 1.44.14 exists on
    PyPI. The plugin needs `mlflow>=3.16,<4`, so pip leaves MLflow alone, but
    see f1 for the rest of its dependencies.
- Terraform layout: no new `.tf` file. Blocks are in database, secrets,
  storage, services, oidc and secrets (infra). The ripple into backup-s3.hcl,
  restore-s3.hcl and haproxy.hcl re-registers those three jobs. That is
  intended, and the gates forced it (restore case list, durable-bucket tests).
  `local.oidc_provider_client_ids` gains the client, and an
  allowed_client_id on `lab` matches the other clients.
- Docs: the how-to has the four sections and Step 1 to 5, and
  `log-in-to-vault.md` exists. `/oidc/ui/user/tokens` matches the plugin
  UI's `/user/:tab?` route under the `/oidc/ui` base. The one-year token cap
  matches `MAX_TOKEN_LIFETIME`. The edge-routes, gcs-backups, seaweedfs,
  orangepi4a, placement and manifesto (I11) edits are consistent with the
  code.
- ADR 0037 is `status: draft`. The okf-bundle rule wants drafts settled with
  the operator before the PR is marked ready, so this is not a review defect.

## Findings

- f1 (contract, blocking): runtime `pip install` on every start in
  `deployments/applications/services/mlflow.hcl:68` replaces the image the
  plan names. The transitive dependencies float, so a plain restart can ship
  a different server. Fix it one of two ways. Build an arm64 image with the
  plugin, psycopg2 and boto3 baked in from a locked set, push it to the
  cluster registry like the other custom images, and update the component
  page's "Start-up needs PyPI" trap and the ADR consequence. Or get the
  operator to amend the plan to accept install-at-start, and pin the full
  set with a constraints file.
- f2 (docs, not blocking): reword "every route but /health" in
  `docs/reference/edge-routes.md:55`, ADR 0037 lines 4, 30 and 62,
  `.okf/components/mlflow.md:50` and the jobspec comment at line 40. Say
  that every data route, UI pages and API and `/v1/traces` alike, needs a
  credential, and that the plugin leaves sign-in, static assets and API docs
  open. The job is not applied yet, so editing the jobspec comment costs
  nothing.

## Notes

- `.okf/summary.md` also trims two unrelated sentences, probably to stay
  under 500 words. That is harmless.
- r5, after apply, must check these:
  - The infrastructure plan adds only the client, its allowed_client_id and
    the KV secret, and updates in place the provider's client list, the
    haproxy, backup-s3 and restore-s3 jobs, the backup and restore IAM
    policies, and the firewall rules.
  - The applications plan adds two databases, a role, KV secrets, the
    bucket, its IAM and keys, the job and the firewall entry, and nothing
    else.
  - The task log shows a successful start, with the expected
    `vault-workload` client-registration warning only.
  - `/health` returns 200 through the edge.
  - An unauthenticated GET `/` and POST `/v1/traces` both return 401.
  - Vault sign-in returns to `/callback/vault` over https, which proves
    TRUSTED_PROXIES took effect.
  - A token made in the UI and used as basic auth by an SDK client produces
    a trace the operator sees.
  - A job restart keeps the session and the token, which proves
    `mlflow_auth` and SECRET_KEY persist.
