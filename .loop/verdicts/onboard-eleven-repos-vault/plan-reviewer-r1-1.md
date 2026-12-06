---
type: verdict
title: 'Verdict: onboard-eleven-repos-vault plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of onboard-eleven-repos-vault: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-06T12:35:12+00:00'
slug: onboard-eleven-repos-vault
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan applies the onboard-repo procedure to eleven repos, and it does exactly what that procedure says. Every claim it rests on holds against the repo and GitHub. All eleven repository names are lowercase, all have a `lab` Environment, and all use `main` as the default branch. The seven repos given `ov_sync` are exactly the seven that have `docs/` or `.okf/` at the root. The underscore in `openviking_extensions-openviking-sync` is safe everywhere the key is used. No unlisted risk could break the plan.

## Checked

- GitHub, through `gh api`, for each of the eleven repos: the `full_name` has the casing the plan claims, so the key and the `repository` claim match the token's literal value (Leo was the one exception before this ticket). `lab` is in every repo's environments list, and toiminnot also has `github-pages`. The default branch is `main` for all eleven. The root folders `docs`/`.okf` exist in openviking_extensions (both), pytest-linemap, arreios (.okf), shakedown, embark, convert and data-platform-serious-game, and in none of skills, toiminnot, devcontainers or clx. This matches the plan's split.
- Where the key goes:
  - `vault_jwt_auth_backend_role.github_ci` `role_name`.
  - `vault_identity_oidc_role.ci_ov_sync` named `ci-<key>`. Vault's generic name pattern allows `\w`, which includes `_`.
  - `vault_policy.ci_ov_sync` named `ci-ov-sync-<key>`. Vault lowercases policy names, and `_` is not affected, so it does not drift the way a capital letter did for Leo.
  - In `local.seaweedfs_iam` (deployments/infrastructure/services.tf), the SeaweedFS policy name, `roleName` and `roleArn` `arn:aws:iam::role/ci-<key>`. IAM role names allow `_`. The trust condition pins `ci_repository`, not the key. The policy resource is `ov-sync/JasperHG90/openviking_extensions/*`, a plain S3 key prefix.
  - The openviking-sync action builds `ci-$login_role` and the role ARN from the key. The bucket prefix comes from `$GITHUB_REPOSITORY`.
  - The consumer's `LoadMapping` (applications/ov-sync-consumer/internal/consumer/mapping.go) checks only the `<owner>/<repo>/` shape and the `viking://` scheme.
- `test_default_callers` compares dicts, so key order there is a style rule and cannot cause a failure. No existing key starts with `openviking`, so `_` versus `-` sort order does not matter.
- Problems, Goals and Outcomes against the prose: one cause (no caller entries) gives one problem. O1 (Terraform and test edits) cannot ship alone and is correctly `support`. O2 (applied roles) is the behaviour, needs O1, and its touches and checks match prose steps 1 to 4. The eval rows match the onboard-repo plan-content limits.

## Findings

None.

## Notes

Expect one `nomad_job.seaweedfs` in-place update carrying seven new policies and roles together. That is the same resource the skill allows, just with more entries, and the skill's step of waiting for :8333 still applies before the apps plan.
