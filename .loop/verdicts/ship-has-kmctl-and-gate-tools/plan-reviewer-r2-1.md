---
type: verdict
title: 'Verdict: ship-has-kmctl-and-gate-tools plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of ship-has-kmctl-and-gate-tools: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T19:19:42+00:00'
slug: ship-has-kmctl-and-gate-tools
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both findings are resolved, and I found no other risk that could break the plan.

## Checked

- Read the revised plan and its outcomes. They match the prose, and O3 now touches SOUL.md.
- Read `follow`, `finish` and `ended` in `github_ship.py`, in the worktree of `hermes-hands-code-to-ship`, which lands first. By reading only; I ran no test of it.

## Findings

**p1: resolved.** The claim holds. `follow` stores `[count + 1, commit]` in `tries` in the same update that queues the run. `finish` sets the state to `idle` and leaves `tries` alone. The next look finds `last == commit`, builds the same `tries` and returns without a run. A comment by the operator resets the count but keeps the commit, so it starts one run for the comment and none for the check. The cost is one run for each new commit that still fails, until the limit of three tries.

**p2: resolved.** O1 says what the tools do, the guard refuses `new` with `draft: false`, and the plan states that the shell remains and the merge is the boundary.

## Notes

Build notes:

- "End the run" should mean: call `github_ship_done` and say that the record waits for the operator. Without that call `finish` sends the operator "ended without an answer. Write a comment there to try again", which is wrong here.
- "Cannot repeat" is true for one commit. A later commit with the draft still open starts a run again, and after the third try the operator gets "still fails after 3 tries".
- In the guard, allow `new` only when `draft` is absent, null or exactly `true`. kmctl's argument is a pydantic bool, which may also read `"false"` or `0` as false. Test the call through `tool_call` too.
- The test for p1 should run `follow`, `finish` and `follow` on one commit, and also with a comment in between.
