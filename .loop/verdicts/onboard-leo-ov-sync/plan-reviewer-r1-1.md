---
type: verdict
title: 'Verdict: onboard-leo-ov-sync plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of onboard-leo-ov-sync: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T19:26:38+00:00'
slug: onboard-leo-ov-sync
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Pass. The plan repeats the kmctl onboarding (f1cf39f8) for JasperHG90/Leo, and every name in the chain has a consistent case when Leo's workflow logs in with the lowercase key.

## Checked

Checked against the repo and GitHub:

- `gh api repos/JasperHG90/Leo` returns full_name `JasperHG90/Leo`, and its environments list already holds `lab`. The `repository` claim and `GITHUB_REPOSITORY` both carry `Leo` with a capital.
- Key `leo-openviking-sync` gives the Vault policy `ci-ov-sync-leo-openviking-sync` (machine_roles.tf), the identity-token role `ci-leo-openviking-sync` (oidc.tf), and the SeaweedFS role and policy `ci-leo-openviking-sync` (local.seaweedfs_ci_callers, services.tf). All lowercase, so Vault's lowercasing of policy names causes no drift. A capital key would drift, as the plan says.
- The repository-valued fields keep GitHub's case: the jwt-github bound_claims (`repository`, `workflow_ref` = `JasperHG90/Leo/.github/workflows/openviking-sync.yaml@refs/heads/main`), the SeaweedFS trust condition `oidc:ci_repository = JasperHG90/Leo`, and the S3 resource `arn:aws:s3:::ov-sync/JasperHG90/Leo/*`.
- `.github/actions/openviking-sync/action.yml` derives the credential role as `ci-` + the token's `meta.role`, which is the role name used at login, and uploads under `--prefix "$GITHUB_REPOSITORY"`, which is `JasperHG90/Leo`. That matches the S3 policy and the consumer map key `JasperHG90/Leo/`.
- The target `viking://user/jasper/resources/projects/leo/` is next to leo-consumer's `viking://user/jasper/resources/leo/`, not inside it and not holding it, so the consumer's catch-up deletes cannot reach leo-consumer's tree.
- Leo's live workflow asks for `vault-role: Leo-openviking-sync` and pins localstack 92cc297a. The plan says that has to change to the lowercase key, and gives that change to the operator. Until it changes, G1 is not met. The plan is open about this, and O2's check (the Vault role exists) does not claim the sync works end to end. That is a scope choice the operator made, not a defect.
- Facts against prose: O1 (support: Terraform and test edits) and O2 (behaviour: applied role, needs O1) match steps 1 to 4. P1 is one cause. The touches cover what the prose changes.

## Findings

None.
