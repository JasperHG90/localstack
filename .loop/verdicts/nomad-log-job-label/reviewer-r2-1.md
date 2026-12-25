---
type: verdict
title: 'Verdict: nomad-log-job-label reviewer round 2'
description: 'reviewer verdict for round 2 of nomad-log-job-label: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:25:14+00:00'
slug: nomad-log-job-label
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The two fixes from the separate review are correct and tested: task "alloy" now restarts in mode delay, and the poller exits after MAX_FAILURES failed polls in a row so Nomad restarts it and the errors show in task events. My own gate_stamp is green. f1 is not fixed. The rewrap moved the 120-column overflow down one line, so line 194 is now 120 characters. It is still a nit and does not block.

## Checked

- Ran gate_stamp myself: green, fingerprint 49333692abb372e148e481d099875e6be1bd49f9063630094a8bf0ba24cd083c. pre_commit and cli_tests passed. r1 ran 3 tests, r2 ran 7, r3 ran 9, r4 ran 64, r5 ran 1661 plus kmctl check, all passing.
- f1: I listed every line of .okf/components/observability-pipeline.md over 80 columns, then only the added ones in `git diff --cached`. Line 193 ("makes this the rule...") is now short, but line 194 ("labels through the podman socket ... reports no") is 120. The other long added lines are a link target and a table row, and both are fine.
- Alloy restart block (alloy.hcl): attempts 2, interval 30m, delay 15s, mode delay. Mode delay waits out the interval and keeps trying instead of failing the alloc, which matters for a system job that Nomad does not replace. The comment states that reason. `test_nomad_allocs_task_alloy_oom_kills_never_fail_the_alloc` finds the first `restart {` inside `task "alloy"` and asserts mode == "delay". That is the new block, since the task holds no other restart block, so the test fails if the mode goes back to fail or the block is removed. The nomad-allocs task keeps its own restart block (3/5m/delay).
- Poller (nomad_alloc_targets.py): `failures` resets on a good write and counts up on each exception. The process re-raises once failures >= MAX_FAILURES, or on the first failure under --once. `write` only replaces the file after a successful fetch, so the last good file stays in /alloc while Nomad restarts the task, and Alloy keeps enriching from it. With a 10 s interval plus a 10 s socket timeout, 6 failures takes about 1 to 2 minutes, which is reasonable.
- The poller tests: `test_repeated_errors_end_the_process_so_nomad_restarts_it` runs the long-running loop (no --once) against a real Unix-socket server returning 403, sets MAX_FAILURES=3, and asserts RuntimeError after exactly 3 requests. `test_a_good_poll_resets_the_failure_count` feeds 403,200,403,200,403,403 with MAX_FAILURES=2 and asserts exactly 6 requests. That fails if the counter does not reset or if it exits too early. These also close the gap I noted in round 1, where the swallowed-exception path was not exercised.
- The docs paragraph about the sidecar and Alloy memory still matches the code, and nothing in monitoring.md or ADR 0052 contradicts the new restart or exit behavior.

## Findings

- f1 (open, nit, not blocking): the overflow moved instead of going away. .okf/components/observability-pipeline.md:194 is 120 characters. Reflow the paragraph to 80 columns.

## Notes

The `test_nomad_allocs_task_alloy_*` names carry the `nomad_allocs_task` prefix only so that r3's `-k` filter selects them, even though they test task "alloy". That is fine.
