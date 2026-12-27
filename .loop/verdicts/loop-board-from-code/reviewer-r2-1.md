---
type: verdict
title: 'Verdict: loop-board-from-code reviewer round 2'
description: 'reviewer verdict for round 2 of loop-board-from-code: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T10:13:37+00:00'
slug: loop-board-from-code
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings from round 1 are fixed, and the fixes broke nothing. The change can be committed.

## Checked

- Scope: the script is byte for byte the one I reviewed in round 1. In the test file only the parameters of `test_a_changed_view_is_replaced` changed.
- Gates: I re-ran `gate_stamp`. It is green on fingerprint 339b3639: `pre_commit`, `cli_tests` and r1 to r9. r3 now runs six cases.
- Mutation: in a scratch copy I removed the `BOARD_LAYOUT` comparison again. The two new cases fail, one per view name, and the other 34 tests pass. Without the mutation all 36 pass.
- Docs: I read the changed part of the reference against `ensure_views` and the project lookup. Both new statements are true, and the order "made again, then deleted" matches the code.
- r10, by judgment: still passes. The how-to asks for no click in a project and says how to rebuild a lost board.

## Findings

- f1: resolved. The new case starts from a table view that reports the right column field, which only the layout check can catch.
- f2: resolved. The reference says the old view goes with any filter or sort saved on it, and warns against renaming the project.
