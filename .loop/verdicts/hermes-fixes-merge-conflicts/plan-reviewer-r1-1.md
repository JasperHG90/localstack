---
type: verdict
title: 'Verdict: hermes-fixes-merge-conflicts plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-fixes-merge-conflicts: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T18:53:45+00:00'
slug: hermes-fixes-merge-conflicts
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No risk found that could break the plan. `follow()` already reads the pull request each minute, and its per-check count fits a conflict as one more named check.

## Checked

By reading code, not by running it:

- `follow()` in `github_ship.py`: it reads `pulls/{pr}`, whose answer carries `mergeable` and the base branch. One run per commit, three tries, the Telegram message and the reset after a comment all work on a name in `tries`, so a conflict entry gets them. `true` has to remove the entry and `null` has to leave it.
- `git_push_proxy.py`: it checks only the refs in a push, so a merge commit on `hermes/issue-N` passes if that branch is in the allowed list. No forced push is needed.
- The `github-ship` prompt: it makes a full clone and checks out the existing branch, so the base branch is there to merge.
- Pull request 237: `gh pr view` reports it open and CONFLICTING on `hermes/issue-230`, as the plan says.
- The facts (P1, G1, O1) match the prose.

## Findings

None.

## Notes

For the builder, none of them blocking:

- The claim that GitHub takes a workflow file another branch already has is not tested in this repository for a GitHub App. The plan has a fallback if GitHub refuses, so the outcome narrows but does not break. A live merge that brings in a changed workflow file would settle it.
- Step 5 of the prompt says "You cannot change files in .github/workflows". A run could read that as a reason to keep the branch's old workflow files in the merge, which would undo main's change when the pull request is merged. The conflict task should say to take the base branch's version of those files, and to stop and say so if the push is refused.
- After a comment, `tries` keeps the last commit, so a conflict already tried on that commit is not named in the new run's task. Checks behave the same today.
