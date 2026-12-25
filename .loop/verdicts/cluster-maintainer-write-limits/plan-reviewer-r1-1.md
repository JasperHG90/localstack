---
type: verdict
title: 'Verdict: cluster-maintainer-write-limits plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-write-limits: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T21:51:08+00:00'
slug: cluster-maintainer-write-limits
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, but the plan needs a revision before building. The reason given for allowing five job files is false, and the branch move can drop a person's commit. The third finding is a small correction to the facts. The claim about the merge time holds.

## Checked

- **Job files:** read all five in full, plus the `nomad-workloads` policy and role, `machine_roles.tf` and the Nomad client template. This is what the repository configures. I did not check the live cluster.
- **Branch move:** read `OpenPR` and its callers at commit 6cc5fea29. Read the GitHub ruleset: it blocks forced updates on the default branch only, so nothing on GitHub's side protects a maintainer branch.
- **Merge time:** `GET /issues?state=all` returns `pull_request.merged_at`. It is set for exactly the ten pull requests that the pulls list shows as merged, and empty for number 12, which was closed without a merge.
- **Pull request lookup:** `GET /pulls?state=all&head=OWNER:BRANCH` finds a merged pull request. With a bare branch name GitHub ignores the filter and returns unrelated pull requests. Row r3 already requires the owner.
- **Unchanged path:** `open_update_pr` replaces only the captured version, with a version taken from a numeric release tag, in the files `components.yaml` names. The plan's claim about it holds.
- **Risks and rows:** the plan lists no risk, so there was no spike or acceptance to check. Read the six unsigned eval rows as they stood during this review.

## Findings

- **p1**: a job file decides what its job may do. Its name selects the Vault secrets it can read, and its driver, volumes and `vault` block select the rest. A person still merges, but the code's own comment says the limit exists because such edits are easy to miss in a review. The simplest fix is to allow only Markdown under `docs/` and send job file changes to an issue. If job files must stay, limit the edit to named fields such as `cpu` and `memory`. Dropping only some of the five is not enough, because any of them can be renamed or given another driver. Row r1 has to change with it.
- **p2**: check the branch before the forced move. For example, move it only when it is one commit ahead of main and that commit carries a marker the maintainer writes. Otherwise refuse and leave it alone. Add a row where the leftover branch holds someone else's commit.
- **p3**: mark O2 and O3 as `behaviour` and split P3 in two. The split check already said yes and the plan was kept whole under the grant, so this only makes the recorded facts true.

## Notes

- Ask for the branch's pull requests before creating the branch, not only after creation fails. Otherwise a closed pull request whose branch was deleted is proposed again. Row r3 covers only a branch that still exists.
- No spike is needed. Reading the code and the public API settled each question.
