---
type: verdict
title: 'Verdict: onboard-eleven-repos-vault reviewer round 1'
description: 'reviewer verdict for round 1 of onboard-eleven-repos-vault: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-06T12:50:58+00:00'
slug: onboard-eleven-repos-vault
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change adds the eleven callers, the seven ov-sync prefixes and the matching test entries, and nothing else. The live Vault state and fresh plans of both roots match the tree. Pass.

## Checked

- Diff against main (worktree): only `deployments/infrastructure/variables.tf`, `deployments/applications/services.tf` and `cli/tests/test_lab_auth_action.py` change. The `.loop/` lines in `git diff main` come from main moving ahead, not from this branch.
- r1: `uv run --directory cli pytest tests/test_lab_auth_action.py -q` gives 15 passed. `test_default_callers` renders the caller map through Terraform's own expressions and compares it to an exact dict. `test_ov_sync_prefix_map` parses the `prefixes` block in services.tf and compares it to an exact dict. If any entry is missing or wrong, or an extra one is added, both fail. ov_sync is true for exactly openviking_extensions, pytest-linemap, arreios, shakedown, embark, convert and data-platform-serious-game, and false for skills, toiminnot, devcontainers and clx. Callers are in key order.
- r2 (live, judged): `vault read auth/jwt-github/role/<key>-openviking-sync` for all eleven keys shows `bound_claims` repository JasperHG90/<repo>, ref refs/heads/main, environment lab, and workflow_ref `JasperHG90/<repo>/.github/workflows/openviking-sync.yaml@refs/heads/main`. The seven ov_sync keys carry `ci-ov-sync-<key>` in token_policies and have `identity/oidc/role/ci-<key>-openviking-sync` (key identity-tokens, client_id seaweedfs, ttl 900). The four others have only `default` and no OIDC role. A fresh `terraform plan -lock=false` of infrastructure shows only the 15 always-replaced `null_resource.firewall` entries (15 add, 0 change, 15 destroy). So nomad_job.seaweedfs and every Vault resource match the tree. The applications plan shows "No changes", so the consumer job runs with the seven prefixes. `gh api .../environments` shows `lab` in all eleven repos. No saved .tfplan files are left in session scratchpads.
- r3 (judged): no existing caller, prefix or expected test entry changes. In services.tf the existing prefix lines change only in whitespace, from `terraform fmt` realigning the `=` column. Keys match the lowercase repo names, so the Vault lowercasing trap noted on the Leo entry does not apply.
- Lint: `ruff check` and `ruff format --check` on the test file pass. The one 120-character line (data-platform-serious-game prefix) is exempt from E501 because it ends in a URL-like token that starts before column 100.
- Gates: `gate_stamp onboard-eleven-repos-vault` was denied by the session's permission classifier, so I could not re-stamp. I re-ran the r1 command and the ruff checks myself instead, as listed above. The ticket's recorded stamp 418bb8ad is green for pre_commit, cli_tests and r1.

## Findings

None.

## Notes

The openviking_extensions prefix in the test is wrapped in parentheses, but the longer data-platform-serious-game line is not. This is cosmetic only and both pass ruff. Remove the `.ssh` symlink in the worktree before landing, as the author planned.
