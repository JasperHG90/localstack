---
type: verdict
title: 'Verdict: alloy-durable-positions reviewer round 2'
description: 'reviewer verdict for round 2 of alloy-durable-positions: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T08:10:49+00:00'
slug: alloy-durable-positions
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

This was a narrow round, and both docs findings sent back are fixed. The new text matches the code, the regenerated index matches the new description, and the stamp is green. The work passes.

## Checked

- f1: `.okf/architecture/deployment-layers.md` now says "all seventeen host volumes". `grep -c 'resource "nomad_dynamic_host_volume"'` on `deployments/infrastructure/services.tf` returns 17. `host-volumes.md` body also says "All seventeen".
- f2: The `host-volumes.md` description now names the `alloy_data` exception. The invariant bullet says Alloy names no node, the volume exists once on each of the five nodes and `cli/tests/test_alloy.py` checks the list. `services.tf:372` has `for_each` over the five hostnames, and `test_alloy_data_volume_is_on_exactly_the_five_nodes` asserts that set. The new table row and the "Five infrastructure jobs carry depends_on" line agree with `services.tf:819`. `.okf/components/index.md` repeats the new description word for word.
- gate_stamp alloy-durable-positions: green, fingerprint 0cc1650f3403..., with pre_commit, cli_tests, r1 (4 passed), r2 (3 passed) and r3 (1442 passed, kmctl check included). r4 is a post-apply judgment row and was not run.

## Findings

f1: resolved. The count now reads seventeen, which matches services.tf.

f2: resolved. The description and the invariant now state the alloy_data exception, and the test the text cites pins the five-node list.
