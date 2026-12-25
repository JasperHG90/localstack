---
type: verdict
title: 'Verdict: nomad-alloc-logs-readable plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of nomad-alloc-logs-readable: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:25:01+00:00'
slug: nomad-alloc-logs-readable
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: the deny is an ACL check, the fix is one capability in
one policy, and the spike settles the only listed risk with source and live
evidence. One scope gap: two pages besides terraform-roots.md say the deploy
token cannot read alloc logs, and O2 does not touch them. So the verdict is
fail on that one fact, not on the approach.

## Checked

- Risk 1 against spike:nomad-alloc-logs-readable/1. stdout.txt shows 5 of 5
  nodes denying with the ACL sentinel (500 on remote clients, 403 on
  firebat), while `alloc status` succeeds with the same token. The Nomad
  v2.0.4 source checks show the server and client handlers deny before any
  file is opened, and the agent runs as root. That answers the question of
  whether file mode is a second cause. The policy probe printed "unknown",
  but the plan's own `acl token self` reading covers it, and the post-apply
  live check covers what is left.
- `deployments/infrastructure/machine_roles.tf`: the deploy policy and its
  comment are as the plan says. The comment lists `dispatch-job` and
  `read-logs` as withheld, and the heredoc grants `dispatch-job`. It uses
  `provider = nomad.manage`, so the apply can write the policy. Nomad tokens
  look up policies by name, so tokens already brokered get the new
  capability as well.
- `.okf/components/terraform-roots.md:103-106` says "nothing else", as the
  plan says.
- I grepped `.okf/` and `docs/` for `read-logs`, `alloc logs` and the deploy
  token's grants. docs/reference/monitoring.md:338 and
  docs/reference/gcs-backups.md:84 stay true after the change.
- 2.0 facts: one problem, one behaviour outcome that ships alone, and one
  support outcome that needs O1. They match the prose, apart from p1.

## Findings

- p1: after O1, .okf/components/gcs-backups.md:146 and
  docs/reference/gcs-backups.md:150 both say the deploy/operator token cannot
  read alloc logs and give that as the reason for the restore job's exit
  codes. O2's touches and eval row r2 cover only terraform-roots.md. Add
  both pages to O2, and to r2's check, so they are reworded. The exit codes
  can stay. Only the reason given for them changes.

## Notes

The how-to pages that tell the reader to run `nomad alloc logs` become
correct once the change lands, so they need no edit.
