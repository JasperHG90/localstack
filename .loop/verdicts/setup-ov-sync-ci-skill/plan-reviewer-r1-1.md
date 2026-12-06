---
type: verdict
title: 'Verdict: setup-ov-sync-ci-skill plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of setup-ov-sync-ci-skill: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-06T16:22:13+00:00'
slug: setup-ov-sync-ci-skill
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No risk found that could break the plan. The one listed risk (APM deleting an unlisted skill folder) is settled by spike:onboard-repo-skill/3. The two questions the dispatcher raised (first-run dispatch and gh rights) both hold up against the repo and the environment. Problems, Goals and Outcomes match the prose.

## Checked

- Spike onboard-repo-skill/3 README outcome: APM 0.33.0 install, frozen install and prune left an unlisted skill folder byte-identical. APM only removes its own `deployed_files`. The plan names a skill no APM package ships, which covers the spike's one gap (a name clash).
- `.gitignore` lines 36-38: `/.claude/skills/*` with a per-skill `!` exception, so adding `!/.claude/skills/setup-ov-sync-ci/` follows the existing pattern.
- `gh auth status`: logged in as JasperHG90 with scopes `repo` and `workflow`. `workflow` is the scope GitHub requires to push a branch that adds a file under `.github/workflows/`, so clone, push and `gh pr create` will work.
- First run: the workflow's `paths` filter (docs/**, .okf/**) skips the merge commit, so the plan's `gh workflow run` is needed and works. workflow_dispatch needs the file on the default branch, and after the merge it is there. The dispatched run carries ref `refs/heads/main` and workflow `openviking-sync.yaml`, which match the Vault role's bound claims. Every `vault_ci_callers` ov_sync entry on origin/main uses `ref = refs/heads/main` and `workflow = openviking-sync.yaml`.
- `.github/actions/lab-auth/action.yml` and `openviking-sync/action.yml` declare the inputs the onboard-repo template uses (`vault-role`, `folders`), so a test that copies `test_caller_workflow_template` has real inputs to check against.
- `cli/tests/test_onboard_repo_skill.py` has the three tests (tracked, cited paths exist, template) that the new test copies.
- 2.0 facts: P1 is one cause (a hand step with no checks). O1 is a behaviour that ships alone (the skill and its test). O2 is support: links that need O1 to exist, and `needs: O1` says so. The touches cover every file the prose changes. Eval rows r1-r3 match O1 and O2.

## Findings

None.

## Notes

Build-time details, not plan risks: the skill should read `workflow` and `ref` from the caller entry instead of hard-coding them (they are all the same today), and handle a target repo that already has `.github/workflows/openviking-sync.yaml`. Also, `gh workflow run` can return 404 for a few seconds after a merge while GitHub registers the workflow, so a short retry helps.
