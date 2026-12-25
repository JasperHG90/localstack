---
type: verdict
title: 'Verdict: onboard-kmctl-ov-sync reviewer round 1'
description: 'reviewer verdict for round 1 of onboard-kmctl-ov-sync: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T08:30:40+00:00'
slug: onboard-kmctl-ov-sync
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change adds exactly the caller and prefix the plan names, the tests pin
both exact lists, and live state matches: the Vault role, identity role and
policy exist with the right claims, and the deployed ov-sync consumer carries
the kmctl prefix. Nothing blocks.

## Checked

- Gates: `loopctl gate stamp` from the worktree: pass pre_commit, pass
  cli_tests, pass eval-row r1; stamp green
  4fc9ae4cda414659e671d3eb079b7e4a5f52d78049e5747e5741d5c297a7212f.
- r1: `test_default_callers` compares the rendered `vault_ci_callers` default
  to an exact dict that now holds `kmctl-openviking-sync` with repository,
  ref, environment, workflow, `ov_sync: True` and the plain defaults;
  `test_ov_sync_prefix_map` parses the `prefixes` block in
  `deployments/applications/services.tf` and compares it to an exact dict
  holding `JasperHG90/kmctl/`. Dropping or altering either entry fails the
  test. The row's `fails_when` is asserted.
- r2 (judgment): read-only live checks. `vault read
  auth/jwt-github/role/kmctl-openviking-sync` shows bound_claims environment
  lab, ref refs/heads/main, repository JasperHG90/kmctl, workflow_ref
  JasperHG90/kmctl/.github/workflows/openviking-sync.yaml@refs/heads/main,
  token_policies default and ci-ov-sync-kmctl-openviking-sync.
  `identity/oidc/role/ci-kmctl-openviking-sync` has template
  {"ci_repository":"JasperHG90/kmctl"}; the policy reads only its own token
  path. `nomad job inspect ov-sync-consumer` holds the kmctl prefix and
  version 2 runs with a successful deployment, so the apps root was applied.
  The reported plan contents (3 creates, seaweedfs in place, firewall
  replacements; apps only ov_sync_consumer) match the list the onboard-repo
  skill allows. I did not see the saved plans, which were deleted as the
  skill requires; live state agrees with them.
- r3 (judgment): `git diff HEAD` touches three files and only adds lines: one
  caller block, one prefix line, one entry in each expected test dict. No
  other caller, prefix or test entry changes.
- Consistency: the new prefix does not nest with any other key or target, so
  catch-up deletes cannot cross repos. `docs/reference/github-actions.md`
  describes callers generically and names no list that is now incomplete.

## Findings

None.
