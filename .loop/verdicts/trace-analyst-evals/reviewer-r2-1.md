---
type: verdict
title: 'Verdict: trace-analyst-evals reviewer round 2'
description: 'reviewer verdict for round 2 of trace-analyst-evals: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:51:57+00:00'
slug: trace-analyst-evals
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

The blocking finding f1 is fixed, and so are f2, f3, f5, f6 and f7. f4 is half fixed: the test for the budget's lock misses a lost lock more often than it catches it. The code is right, so this needs no second look.

## Checked

- Read the diff between the two round trees, refs/loop/trace-analyst-evals/r1 and r2, and the code around it.
- Gates: `gate_stamp trace-analyst-evals` is green on fingerprint 507363077b91: pre_commit, cli_tests and rows r1 to r17.
- The analyst package passes in a copy outside the repo, in six runs. `TestOverlappingCallsKeepTheLimits` also passes three times under the race detector.
- Mutations in that copy. These made a test fail: no lock in `copyItems`, no scoring check in `running()`, the raw experiment answer passed to the model, no `secrets.Found`, and no check of caller and made_by.
- With no lock in `budget.spend`, one run of the whole package passed. I then ran the overlap test 60 times, and it failed 24 times.
- f5 as new code: the check joins the input, output, caller and made_by and runs before anything is sent. A match only leaves the call out and counts it, so a false match costs one item.

## Findings

- f1: resolved in `store_test.go` (`result()`) and `evals_test.go`. Passing the raw answer on now fails the test.
- f2: resolved in `cli/tests/test_openobserve_evals.py`.
- f3: resolved in `evals_test.go`, with the fake's `scoring` flag.
- f4: open, not blocking. The copy half is reliable, because the fake waits before each answer. The spend half has no such wait, so the 40 calls often happen to run in turn. Repeat that half with a new budget until a lost lock fails every time, for example 50 rounds, and check it by removing the lock.
- f5: resolved in `evals.go`, with a test for each of the three key forms and for the caller's name.
- f6: resolved in the three pages.
- f7: resolved in the evals README.

## Notes

- Line 79 of the evals README is now 128 characters long. Wrap it at 80 while you are there.
- The stub trace-analyst-evals-reviewer-f5 has nothing left to do and can be dropped.
