---
type: verdict
title: 'Verdict: alloy-persistent-journal reviewer round 2'
description: 'reviewer verdict for round 2 of alloy-persistent-journal: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T10:55:31+00:00'
slug: alloy-persistent-journal
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both doc findings are fixed and the new text is true against `deployments/infrastructure/services/alloy.hcl`. Neither fix adds a new error. The stamp is green. Pass.

## Checked

- I ran `gate_stamp alloy-persistent-journal` myself and it came back green. pre_commit and cli_tests passed. r1 passed with 9 tests, r2 with 9, and r3 with 1798 plus `kmctl check`.
- alloy.hcl: task `alloy` has `memory = 192` and `GOMEMLIMIT = "163MiB"`. Task `nomad-allocs` has `memory = 20`. There is no `memory_max` anywhere in the file.
- f1: the trap bullet at `.okf/components/observability-pipeline.md:255` now says "192 MB for Alloy and 20 MB for its sidecar", fitting the node with the least free memory. That matches the jobspec and the paragraph at line 199, which this change also rewrote.
- f2: `.okf/nodes/orangepi4a.md:145` now says the job reserves 212 MB (192 plus 20) with no `memory_max`. "Raised from 128 MB" is correct for the job total, since 108 plus 20 is 128. The commit it cites, `40b8f7162`, exists and is the ov-dash/OpenFGA memory cut it describes. The removed sentence about alloy.hcl contradicting the measurement no longer applies, because alloy.hcl has no `memory_max` now.
- I grepped both pages for stale 108, 128 and `memory_max` statements about Alloy. The only one left is line 263 ("Those 128 MB add to Alloy's 128"). It is part of the dated 2026-12-09 host-collector measurement, which I left as history in round 1, and this round did not touch it.

## Findings

- f1: resolved at `.okf/components/observability-pipeline.md:255`.
- f2: resolved at `.okf/nodes/orangepi4a.md:145`.

## Notes

The orangepi4a sentence "with no `memory_max`, which oversubscription being off at the server would ignore" is clumsy, but it is accurate.
