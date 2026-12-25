---
type: verdict
title: 'Verdict: onboard-leo-ov-sync reviewer round 1'
description: 'reviewer verdict for round 1 of onboard-leo-ov-sync: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T19:38:49+00:00'
slug: onboard-leo-ov-sync
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change adds caller `leo-openviking-sync` and the prefix `JasperHG90/Leo/` to `viking://user/jasper/resources/projects/leo/`. It matches the plan and the landed onboard-kmctl-ov-sync change line for line. The live Vault role binds the right claims. Pass.

## Checked

- Diff against HEAD in the worktree: three files. `variables.tf` gains one caller entry with a lowercase key and the exact-case `repository`. `services.tf` gains one prefix line. `test_lab_auth_action.py` gains one entry in each exact-equality list. The landed kmctl commit f1cf39f8 touched the same three files, so nothing the procedure needs is missing.
- r1: `test_default_callers` and `test_ov_sync_prefix_map` compare the whole map with `==`, so a missing or wrong Leo entry fails them. I ran `uv run --directory cli pytest tests/test_lab_auth_action.py -q` myself: 15 passed. The auto-mode classifier refused my own `gate_stamp` run, so I am going on the implementer's green stamp for pre_commit and cli_tests.
- r2 (judgment): read-only `vault read auth/jwt-github/role/leo-openviking-sync` shows bound_claims environment=lab, ref=refs/heads/main, repository=JasperHG90/Leo, workflow_ref=JasperHG90/Leo/.github/workflows/openviking-sync.yaml@refs/heads/main, and policies default and ci-ov-sync-leo-openviking-sync. `identity/oidc/role/ci-leo-openviking-sync` has template {"ci_repository":"JasperHG90/Leo"}, and the policy grants read on that token path only. The plan contents (3 creates, an in-place seaweedfs change that only adds the Leo IAM policy and role, firewall always_run replacements, and an apps plan with only ov_sync_consumer in place) match what onboard-repo allows. I did not run any plan.
- r3 (judgment): the diff adds lines only. No existing caller, prefix or expected test entry changes.
- Prefix overlap: `projects/leo/` does not hold or sit under `resources/leo/`, which leo-consumer writes.
- Docs: the how-to for requesting lab access uses kmctl as its example and still holds true. No doc lists every caller.

## Findings

None.

## Notes

Leo's workflow still asks for `vault-role: Leo-openviking-sync`. Per the plan, that change belongs to Leo and goes to the operator.
