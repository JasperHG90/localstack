---
type: verdict
title: 'Verdict: docs-staleness-fix plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of docs-staleness-fix: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-13T19:12:30+00:00'
slug: docs-staleness-fix
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach is sound. Every edit is text in docs, .okf concepts and READMEs, plus one `#` comment in a Terraform `locals` block, and each finding is rechecked before it is edited. No risk I found breaks the plan. Two things need a revision first: the outcomes' facts do not match what each outcome edits (p1), and the plan leaves open the status the built proposals get, where one of the two choices breaks a project rule (p2).

## Checked

- Read the plan, facts.json and the scan findings (8+3+6+21+31 = 69, which matches the plan's count). Mapped every finding's file onto the outcome touches.
- The comment at deployments/applications/services.tf:62-66 is a `#` comment inside `local.firewall_rules`, outside any heredoc or templatefile, so editing it changes no Terraform plan.
- Spot-checked findings against the code: otel-postgres.hcl:14 pins it to ubuntu, `ScrapeJobMissing` is in deployments/applications/openobserve/alerts/cluster-health.json:611, and `seaweedfs_durable_buckets` at storage.tf:72 already includes openviking-v2.
- The section counts in .okf/index.md are hand-written. `kmctl check` passes with them wrong, so a hand edit holds.
- The drawio-export hook can rebuild edge.drawio.png here: /usr/bin/drawio and xvfb-run are installed, and test_cluster_c4.py checks only the structure, not the label text.
- Proposal statuses: seven drafts and one deprecated. The deprecated one (openviking-dashboard) is the only precedent for a built proposal.
- The eval has no rows yet, and the plan's success criterion depends on rows that are still to be written.
- The keep-whole label is on record (grant g23), so plan.split will not act on the facts. They still drive scope, which is why p1 matters.

## Findings

- p1: the touches follow files, not problems. O4 (P4) does not touch the files that hold the placement, reservation and file:line drift, and its eval row checks files under O1 and O2. Two generated indexes that will change are in no touches list.
- p2: the plan does not name the status the built proposals get. `stable` has to come from a person's accept, and `deprecated` follows the repo's own precedent. The planned eval row passes with either.

## Notes

The scan also flagged docs/reference/openviking.md:185, whose example file name has a ticket-id shape (`ABC-1234`). It is not one of the 69. .claude/rules/no-client-data.md and the pre-existing-issues rule suggest handling it in this ticket or recording it for a follow-up.
