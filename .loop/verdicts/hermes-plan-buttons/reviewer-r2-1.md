---
type: verdict
title: 'Verdict: hermes-plan-buttons reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-plan-buttons: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T14:33:55+00:00'
slug: hermes-plan-buttons
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed, and the fix broke nothing it touched. Pass.

## Checked

- Read `pressed()` and the new test in the worktree.
- Ran the tap and button tests: 18 passed. I did not run the gates again. The builder reports them green at fingerprint 6595d540738d.
- In a scratch copy I narrowed the edit's `except` to OSError and ValueError again. The `IncompleteRead` case of `test_the_result_comes_when_the_buttons_cannot_change` then failed, so the test does catch the old behavior.

## Findings

- **f1**: resolved. `ship.tell(said)` now runs before the edit, outside the lock as before, and the edit's `except Exception` logs the error. The tap's answer is the same as before.
