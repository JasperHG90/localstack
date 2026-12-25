---
type: verdict
title: 'Verdict: nomad-alloc-logs-readable plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of nomad-alloc-logs-readable: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:25:51+00:00'
slug: nomad-alloc-logs-readable
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan closes p1. O2 now touches both gcs-backups pages, its check says neither page may claim the token cannot read alloc logs, and eval row r2 checks the same. The approach is unchanged and still sound: one capability added to one policy, and the spike settles the only listed risk. No open risk could break the plan.

## Checked

- p1: `.okf/components/gcs-backups.md:146` and `docs/reference/gcs-backups.md:150` still hold the claim. Both are now in O2's touches and checked-by, and r2's behavior and fails_when name both pages. The prose says the exit codes stay and only the reason changes, which matches.
- I grepped `.okf/` and `docs/` again for `read-logs` and "cannot read ... log". The only hits are those two lines, so nothing else needs to change.
- Risk 1 against spike:nomad-alloc-logs-readable/1: 5 of 5 nodes deny with the ACL sentinel and no path, `alloc status` succeeds with the same token, and the Nomad source denies before any file is opened. Nothing has changed since round 1.
- `deployments/infrastructure/machine_roles.tf`: the stale `###` comment sits outside the heredoc, so fixing it costs no extra write. Adding `read-logs` changes the `rules_hcl` heredoc, which is the intended single change to `nomad_acl_policy.deploy`.
- 2.0 facts: P1, G1, O1 (behaviour, ships alone) and O2 (support, needs O1) match the prose. O2's touches now cover every page the prose says changes.

## Findings

- p1: resolved. Both gcs-backups pages are in O2's touches and checked-by and in eval row r2.

## Notes

The plan names `.okf/components/terraform-roots.md` as the page to update. The comment fix in machine_roles.tf is covered by r2 even though O2's touches leave that file to O1. That is consistent, because O1 already touches the file.
