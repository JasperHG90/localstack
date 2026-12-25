---
type: verdict
title: 'Verdict: mlflow-kmctl-traces plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-kmctl-traces: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-02T10:24:26+00:00'
slug: mlflow-kmctl-traces
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Nothing found would break the approach. The four risks are settled by spike
evidence or by the operator, and the repo claims hold. Two facts in Outcomes
disagree with the prose: a Bifrost how-to move that fixes no listed problem
sits inside O2, and the decision record the prose promises is in no outcome's
touches. Both are quick revisions to the facts. Neither needs a rethink.

## Checked

- R1: spike 2 README and outcome. A Bearer identity token for an external
  `kmctl-ci@mlflow.lab` lands traces, other experiments get 403, another
  entity with the same claims gets 401, minting and the admin API get 403.
  Spike 5 repeats this for the design the plan actually uses.
- R2: spike 3. The glob role admits the PR, main and branch refs and refuses
  other repos, workflow files, Environments and crafted `workflow_ref`
  values. `user_claim = repository` gives one entity across refs. The
  residual (anyone who can push to kmctl) is accepted by the operator.
- R5: spike 5 (`stdout.txt`, `files/spike5.sh`, `run.json` exit 0). The
  provider config matches `deployments/applications/services/mlflow.hcl:94-103`
  and `:186-209`: the same `OIDC_GROUP_NAME`/`OIDC_ADMIN_GROUP_NAME`
  (`developer,admin`), bearer provisioning on, and two providers. `vault` has
  `admin_source: claims`, `vault-workload` has none. The template
  `{"email": ..., "groups": ["developer"]}` signs in, because the
  `OIDC_GROUP_NAME` gate passes, and lands as group `vault-workload:developer`
  with `is_admin: false`. So `developer` is the right literal: without it
  sign-in fails (spike 4), and it does not make the user an admin, because
  `vault-workload` has no `admin_source`. No Terraform or script in the repo
  grants anything to `vault-workload:developer`, and spike 5 shows another
  vault-workload developer gets 403 on `kmctl-audit`.
- Spike 4 is a negative result and the plan uses it only to explain why
  Terraform does not seed the grant. Its SEED-run leak came from one
  configured provider, and spike 5 closes that with two.
- R3: spike 1, the rejected fallback. It ran against a local container, so it
  left no `kmctl-ci` user on the live MLflow that would block bearer
  provisioning.
- Repo claims: `vault_ci_callers` (`deployments/infrastructure/variables.tf:135`)
  has the shape the plan extends. `github_ci`
  (`deployments/infrastructure/machine_roles.tf:472`) binds four claims under
  `string` and sets `token_policies` from `ov_sync`. `identity-tokens`
  (`oidc.tf:79`) already allows `local.mlflow_audience` (`oidc.tf:223`), and
  `mlflow_terraform` (`oidc.tf:203`) is the same shape as the planned
  `ci_mlflow`. The `ci-mlflow-<key>` name does not collide with the
  ov-sync `ci-<key>` roles. `cli/tests/test_lab_auth_action.py` has
  `test_caller_roles_bind_all_four_claims` and `test_default_callers` as named.
  lab-auth (`.github/actions/lab-auth/action.yml:84-110`) exports `VAULT_TOKEN`
  only when `vault-role` is set, and has no ref check.
- Problems/Goals/Outcomes: one cause, one problem. O1 is support: it cannot
  ship alone because no one sees a role. O2 is behaviour, and it needs O1.
  O1's touches match the prose's Terraform and test changes.

## Findings

- p1: the Bifrost how-to and the move out of the reference page are a second
  change folded into O2. They fix no listed problem, and they could ship
  alone.
- p2: the decision record the prose and R2 promise is in no outcome's touches.

## Notes

Not findings, for the builder:

- The `rendered` fixture in `cli/tests/test_lab_auth_action.py` replaces only
  `vault_policy.ci_ov_sync[key].name`. A new `vault_policy.ci_mlflow` reference
  in `token_policies` needs the same substitution, or the fixture fails.
- `github_ci` has `token_ttl = 300`. The kmctl step that reads the identity
  token must run within five minutes of lab-auth. The minted JWT's own 3600s
  ttl does not depend on the Vault token.
- G1 says the credential "reaches nothing else". The spikes covered
  experiments, tokens, the admin API and grants, but not MLflow's `bifrost`
  gateway endpoint, registered models or prompts. With the default
  `NO_PERMISSIONS` they should be refused. A 403 probe on the gateway endpoint
  in the live acceptance check would make G1's claim measured rather than
  assumed. Anyone who can push to kmctl already holds the `AUDIT_API_KEY`
  Bifrost key, so this would not change the residual.
