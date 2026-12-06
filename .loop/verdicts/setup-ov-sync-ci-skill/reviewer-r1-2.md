---
type: verdict
title: 'Verdict: setup-ov-sync-ci-skill reviewer round 1'
description: 'reviewer verdict for round 1 of setup-ov-sync-ci-skill: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-06T16:31:13+00:00'
slug: setup-ov-sync-ci-skill
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The skill does what the plan asks. It checks the lab side before it touches the target repo, lands the workflow only through a branch and `gh pr create`, never merges, pins this repo's full origin/main SHA, and dispatches and watches the first run after the operator merges. The links and the how-to skeleton are intact, and the gates are green. Three non-blocking findings remain. One is a latent key-derivation bug for repos with capital letters in their names (f1). One is a race in finding the dispatched run (f2). One is a gap between the ref that step 1 notes and the ref that step 4 dispatches (f3).

## Checked

- Gates: I ran `gate_stamp setup-ov-sync-ci-skill` myself and it came back green. pre_commit exit 0, cli_tests exit 0, r1 exit 0 with 3 tests passed. Fingerprint 5d0bfbb9...
- r1: read cli/tests/test_setup_ov_sync_ci_skill.py. It runs `git check-ignore` on the skill (exit 1 required), checks the front matter name and description, checks that every cited path exists, and checks the single workflow template for: no pull_request or pull_request_target, `id-token: write`, `environment: lab`, `cancel-in-progress` False, only declared inputs, and lab-auth then openviking-sync in that order. Breaking any of these would fail the test. The row's fails_when is asserted.
- r2 (judgment): read SKILL.md in full. Step 1 has all four checks (caller with ov_sync on origin/main after `git fetch`, the prefix in services.tf, a live `vault read` of the role, and the lab Environment) and says to stop on any failure. Step 3 clones to the scratchpad, works on the `openviking-sync` branch, pushes that branch and opens a PR against main. It never pushes main, and the opening rules forbid merging. The pin is `git rev-parse origin/main`, the same ref step 1 read, and the skill says never to use a branch or tag. Step 4 checks `MERGED`, dispatches, watches with `--exit-status` and greps for the summary line. The `N to upload, 0 to delete, 0 failed` line and both `Vault refused ...` messages match sync.py:175, lab-auth/action.yml:101 and openviking-sync/action.yml:49. The claim that the paths filter skips the merge commit is right, because the merge changes only .github/workflows. Passes, apart from f1, f2 and f3.
- r3 (judgment): onboard-repo step 6 and the how-to's Additional resources both name the skill by a path that exists. The how-to headings are still Introduction, Prerequisites, Directions (Steps 1 to 4) and Additional resources, and test_how_to_skeleton passed in cli_tests.
- gh flags, checked against gh 2.104.0 `--help`: `gh repo clone REPO DIR -- --depth 1` passes git clone flags after `--`. `gh pr view <branch> --repo` takes a branch. `gh run watch --exit-status` exists. `gh workflow run --ref` takes a branch.
- Caller grep: the keys in variables.tf on origin/main are indented four spaces with a single space before ` = {`, so `^    <repo>-openviking-sync = {` matches the lowercase entries. `-A7` covers through `ov_sync`. The services.tf grep matches the prefix map lines (725 to 733).
- Rules: zero em dashes. The one ` -- ` is inside a code block. No semicolon splices. No tier-1 slop. No client data. .gitignore adds the exception in the same style as onboard-repo's.
- Read-only lookup: JasperHG90/Leo already has openviking-sync.yaml and a lab Environment, so f1 does not block any of the repos waiting today.

## Findings

- f1 (bug, non-blocking): line 20 and every `<repo>-openviking-sync` after it build the key from the repo name as typed. variables.tf:187-189 on origin/main shows the lowercase convention (`leo-openviking-sync`). For a repo with capitals, the skill's own check fails and sends the agent to rerun onboard-repo, and the workflow would carry a key Vault does not know. It is latent because Leo already has its workflow. The plain fix is to lowercase the key, or to read it from the entry whose `repository` matches.
- f2 (hardening, non-blocking): `gh run list --limit 1` right after `gh workflow run` can return nothing, or an older run, before GitHub lists the new dispatch. Add a wait and retry, or filter for `--event workflow_dispatch`.
- f3 (bug, non-blocking): step 1 says to note the caller's `ref` because the first run must use it, but step 4 hardcodes `--ref main`. It can wait: every caller entry today uses `refs/heads/main`, onboard-repo writes only that ref, and the skill says so. The fix is a one-line edit: dispatch with the noted ref's branch, or drop the instruction to note it.
