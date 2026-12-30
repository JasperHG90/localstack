---
type: verdict
title: 'Verdict: macbook-observability reviewer round 1'
description: 'reviewer verdict for round 1 of macbook-observability: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T21:21:09+00:00'
slug: macbook-observability
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says, and the live cluster agrees. No defect found in the job, the role, the rules or the firewalls. Two small non-blocking fixes: stale knowledge pages, and an omission in the Alloy config that its header does not mention.

## Checked

- **Gates:** `gate_stamp` is green: `pre_commit`, `cli_tests` and r1 to r14 passed, none from cache.
- **Rows r1 to r14:** I read each test against its `fails_when`. Each asserts the behaviour on the parsed job, config or rules. None is empty, skipped or mocked.
- **Same tree:** the deployments and bootstrap folders of the copy used for the live record equal this worktree, apart from `__pycache__`.
- **r15, judged from the live record and my own reads:** it holds. The record shows no missing metric in either store, the Hosts page metrics, logs of both Hermes jobs and the Nomad agent, one found span, no node alert for the Mac, 2,577 series, changed=0, and a second plan with only the resources that run on every apply. That plan was targeted at this ticket's resources, not the whole roots. The record says so for the infrastructure root (a missing Google login). The applications plan was targeted too, which its script shows. I accept this, since the targets cover every resource the diff touches.
- **Live, read only:** both `up` series are 1. Both recording rules are healthy, and only one MemTotal series exists per node. Only `/` is exported as a filesystem. No serial number is in the metrics. Port 9100 answers Prometheus's node and refused this machine. OTLP and Alloy's own port listen on loopback only. Alloy's and the collector's export errors all fall in the first four minutes, before the token arrived. Alloy reads three agent logs, and the allocation list names the right jobs.
- **Secrets:** the rendered token files are mode 0644, but the data folder above them is 0700 and owned by the Nomad user.
- **Privacy:** the Mac's names and the battery's serial number have no hit in the worktree's files or the ticket's spike records.
- **Diagram:** the drawing shows the new job with its two arrows, matching the code.

## Findings

- **f1:** `.okf/nodes/placement.md:73` to 85, `.okf/nodes/macbook.md:20`, `.okf/components/terraform-roots.md:54` and `.okf/nodes/orangepi4a.md:109` are now false or incomplete. Plain text fixes.
- **f2:** `config.alloy` drops the span transform that `alloy.hcl` has, and the header gives journald as the only difference. Nothing on the Mac is known to query Postgres today, so nothing is broken now. A comment is enough; copying the processor also works.

## Notes

- The group's restart block (2 attempts in 30 minutes) also covers `nomad-allocs`, which has 3 in 5 minutes on the other nodes. After a Nomad server outage of a few minutes, new allocations on the Mac could lack `nomad_job` for up to about 30 minutes. No change asked.
