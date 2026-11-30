---
type: verdict
title: 'Verdict: mlflow-admin-claims reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-admin-claims: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T21:11:36+00:00'
slug: mlflow-admin-claims
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. The `vault` provider in the rendered
AUTH_PROVIDERS file now sets `"admin_source": "claims"`, `vault-workload`
keeps the plugin default `none`, the new test pins both, and the trap in
`.okf/components/mlflow.md` is accurate. Gates are green on my own stamp.
r3 is a post-apply judgment and cannot be judged before apply.

## Checked

- Gates: `loopctl gate stamp` from the worktree reported pass for
  pre_commit, cli_tests, eval rows r1 and r2, and "stamp green:
  a4dbdac9ce2e05f773a782e1b0511452002f67735b11601059b6ec080acff344".
- JSON validity: the template still parses. `_providers` strips the Go
  template actions and runs `json.loads` on the result, and both the
  existing provider test and the new test pass. The added key sits between
  two existing keys with a trailing comma, so no comma is missing.
- r1 test strength: in a scratch copy outside the worktree I deleted the
  `admin_source` line from `vault` and the test failed. I restored it, added
  `"admin_source": "claims"` to `vault-workload`, and the test failed again.
  Both halves of `fails_when` are caught.
- Plugin premise: read mlflow-oidc-auth 11.5.0 from the spike venv.
  `provider_registry.py:579` defaults `admin_source` to `none` for any
  provider not named `default`. `provisioning_policy.admin_from_claims`
  returns False unless `admin_source == "claims"`, and its callers
  (`routers/auth.py:1309`, `middleware/auth_middleware.py:563`) pass the
  global `OIDC_ADMIN_GROUP_NAME`, which the jobspec sets to
  `developer,admin`. Spike 1 settles R1 (existing user rows update on a fresh
  sign-in).
- Workload safety: `deployments/infrastructure/oidc.tf:209` gives the
  `mlflow-terraform` token `groups = ["developer"]`, so the trap's reason for
  keeping `vault-workload` at `none` is true. `.okf/components/mlflow.md:135`
  (Terraform provisions a non-admin user) stays true.
- Consistency: `.okf/components/mlflow.md:72-74` ("everyone who gets in is
  an MLflow admin") was false before this change and is true after it. The
  jobspec comment and the test comment match the plugin source.
- r3 (judgment): not judgeable before apply. After apply and a fresh
  sign-in, the operator must confirm that adding a gateway provider works
  and that `bifrost` shows in the judge form.
- Checklist: none printed, so `checklist` is `{}`.

## Findings

None.

## Notes

The new trap bullet joins two clauses with a semicolon ("The `vault`
provider sets it; `vault-workload` must not"). The slop rule marks this as
low confidence and something to raise, not to rewrite. It is fine as it is.
