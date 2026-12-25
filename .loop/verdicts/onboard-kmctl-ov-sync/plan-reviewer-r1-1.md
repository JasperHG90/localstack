---
type: verdict
title: 'Verdict: onboard-kmctl-ov-sync plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of onboard-kmctl-ov-sync: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T08:17:59+00:00'
slug: onboard-kmctl-ov-sync
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. "Could invalidate this plan" is `none`, and
the repo bears that out.

## Checked

- `vault_ci_callers` (deployments/infrastructure/variables.tf:135) holds four
  callers. The only kmctl one is `kmctl-knowledge-audit` (`any_ref`, MLflow),
  as the plan says. The new entry uses `ref`, so it passes the
  ref/any_ref validation.
- Everything built from the map is keyed by caller name, not by repository:
  `vault_jwt_auth_backend_role.github_ci` (machine_roles.tf:494),
  `vault_identity_oidc_role.ci_ov_sync` named `ci-<key>` (oidc.tf:169), and
  the SeaweedFS role (services.tf:527). So a second kmctl caller cannot
  collide with the first. Both kmctl roles share `user_claim = repository`,
  so they map to one Vault entity. The two localstack callers already do
  the same, and policies are attached per role.
- The `prefixes` map (deployments/applications/services.tf:724) has no kmctl
  entry yet. `test_ov_sync_prefix_map` and `test_default_callers` compare
  dicts, so order does not matter, and those are the only exact lists.
- O2's check `vault read identity/oidc/role/ci-kmctl-openviking-sync` matches
  the `ci-${each.key}` name.
- Facts against prose: one problem, one goal, O1 (support: code and tests,
  which change nothing live on their own) and O2 (behaviour: the applied
  role, needs O1). They match the intent's three steps, and the `touches`
  fields match.

## Findings

None.

## Notes

These are for the builder, not findings. `vars/prod.tfvars` is git-ignored, so
a fresh loop worktree will not have it, and the plan command fails loudly until
it is copied in. The skill's "plan may hold only" check handles drift from other
tickets that are in flight, such as ov-sync-consumer-skip-binary touching
`nomad_job.ov_sync_consumer`. The eval has no rows yet.
