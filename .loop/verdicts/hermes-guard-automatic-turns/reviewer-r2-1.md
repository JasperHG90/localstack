---
type: verdict
title: 'Verdict: hermes-guard-automatic-turns reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-guard-automatic-turns: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T21:08:17+00:00'
slug: hermes-guard-automatic-turns
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed, and the fix opens nothing new. The change can be committed.

## Checked

- **The fix, by reading.** `turn_problem()` catches every `Exception` around the import, the read and the two marks, and then returns a refusal reason. It gives None, which means the operator's turn, only after both marks were read and are off. So a caught error can only refuse a judged call. Calls the guard does not judge ignore the reason and pass.
- **The test.** `test_a_moved_private_name_leaves_the_other_tools_alone` now also runs with a real ContextVar that has no default and is unset. Its helper first requires that `mcp__mac__events` is refused, then that the other tools pass. In round 1 I saw this same state raise LookupError for both kinds of call, so the test would fail without the fix.
- **Gates.** I ran `tests/test_mac_tools.py` in the worktree: 191 passed. I ran no new stamp. The recorded stamp for this tree (fingerprint d4fe4424) is green, with all 22 results passed.
- **Scope.** The size of the diff in the other five files is the same as in round 1. I did not review them again.

## Findings

**f1**: resolved, in `turn_problem()` at line 102. The plan's words "reads the message only for a call it has to judge" are still not literal, because the read stays at the top of `guard()`. What the plan wants from it, that other tools keep working after an update, now holds.

## Notes

The live check in O1, one typed question and one `/loop` tick, is still to do after the deploy.
