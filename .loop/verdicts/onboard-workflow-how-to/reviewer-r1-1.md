---
type: verdict
title: 'Verdict: onboard-workflow-how-to reviewer round 1'
description: 'reviewer verdict for round 1 of onboard-workflow-how-to: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T08:39:23+00:00'
slug: onboard-workflow-how-to
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The new how-to does what the plan asks. It is written for an agent in another
repository, never tells it to edit localstack's Terraform, and matches the
onboard-repo skill's four inputs, role key rule and caller workflow
byte for byte. Every path, input and action string checked out except one
cause attributed to the wrong error. That is a plain docs fix, so the label is
fix.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit pass, cli_tests pass, r1
  pass, r2 pass, r4 pass, stamp green
  95289c80bfb9c6ccf502d235555cd6a5590a578d763a461a214f3bef85ed0baf.
- r1: `cli/tests/test_how_to_skeleton.py` walks every page in `docs/how-to/`,
  so it covers the new page. The page has the title, the four H2 sections in
  order, and Steps 1 to 5 with no gaps.
- r2: `just kmctl-check` passes, and `docs/how-to/README.md` carries the new
  entry, generated from the page's description.
- r4: both how-tos link the new page under Additional resources (diff read).
- r3 (judgment): read the page against `.claude/skills/onboard-repo/SKILL.md`.
  The four inputs (repo, workflow, sync docs, folders) and their defaults
  match. The role key rule `<repo>-<file name without extension>` agrees with
  the skill and with `kmctl-knowledge-audit` / `knowledge-audit.yml` in
  `deployments/infrastructure/variables.tf`. The caller workflow is identical
  to the skill's, pinned to `<sha>`. The error strings exist:
  `Vault refused role $VAULT_ROLE` and
  `the calling job needs permissions: id-token: write` in
  `.github/actions/lab-auth/action.yml`, `Vault refused identity token $role`
  (role `ci-<login role>`) in `.github/actions/openviking-sync/action.yml`,
  and `uploaded {prefix}{path}` with prefix `<owner>/<repo>/` plus the
  `N to upload, N to delete, N failed` summary in `sync.py`. The links
  `docs/reference/cli-login.md` and `docs/reference/github-actions.md` exist.
  The page tells the reader that the operator runs the skill and applies
  Terraform, and never tells the reader to do it. One cause is wrong (f1).
- Consistency: the `docs/README.md` entry is needed by `test_docs_index.py`.
  The page belongs in `docs/how-to/` under docs-layout. No em dashes, no
  semicolon splices, no tier 1 slop words.

## Findings

- f1 (docs, not blocking): a wrong or missing GitHub Environment fails at the
  Tailscale join, before the Vault login, so `Vault refused role <key>` cannot
  be caused by it. Drop "or the Environment" from that bullet, and add a bullet
  for a Tailscale-step 403 that points at `environment: lab` (and at the
  operator having created the repo's `lab` Environment).

## Notes

`docs/reference/github-actions.md` line 74 already says the federated
identity's subject requires the Environment, which supports f1.
