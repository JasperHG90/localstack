---
type: verdict
title: 'Verdict: ov-sync-consumer-catchup-loop reviewer round 3'
description: 'reviewer verdict for round 3 of ov-sync-consumer-catchup-loop: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-01T09:01:22+00:00'
slug: ov-sync-consumer-catchup-loop
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

f4 is fixed. TestPendingVersionBacksOff, which r5b names, now has a subtest
for a failed update over an existing upload that catch-up later retries. I
disabled `seed`'s pending-and-due branch in a scratch copy and the new subtest
fails. The gate stamp is green. No new finding.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit pass, cli_tests pass,
  rows r1 to r6 and r5b pass, "stamp green:
  6a05561d75880a2575a79c323408a6ea60ee5312c4b8f34ea31691fdbadb52a4".
- The subtest "catch-up retries a failed update over an existing upload"
  (consumer_test.go:1736-1772) is inside TestPendingVersionBacksOff. It
  uploads v1, ages the folder, sets the bucket to v2 and fails one write. It
  then checks 2 adds after the failed event, still 2 after a catch-up that is
  not yet due, and v2 in OpenViking with exactly 3 adds after catch-up at
  +15 min.
- Mutation in /tmp: with catchup.go:117 `return c.repair(ctx, obj)` turned
  into `return nil`, `go test ./internal/consumer/` (prek's Go 1.27.4) fails
  in the new subtest: "OpenViking holds ...v1, want v2". So the test guards
  the branch.
- A second mutation dropped the `!done.settled(...)` guard on line 116. The
  test still passes, because `Apply` checks `settled` again under the key
  lock before any send. The behavior the test asserts (no add before due)
  still holds, so this is a second guard and not a gap.
- The component page diff only rewraps prose.

## Findings

- f1 resolved in round 2 (consumer.go:175-189). Untouched in this round.
- f2 resolved in round 2 (catchup.go:88-100). Untouched in this round.
- f3 resolved in round 2 (ADR 0039 Consequences). Untouched in this round.
- f4 resolved. The new subtest in TestPendingVersionBacksOff covers the
  branch at catchup.go:116-117, and the mutation shows it fails without that
  branch.

## Notes

- The builder said only lines 54 and 137 of .okf/components/ov-sync-consumer.md
  still run past 80 columns. Line 190 ("the event path takes the lock second
  skips the version. Keys are base64url-encoded, ...", 105 columns) is prose
  in the paragraph that was rewrapped, and it is still long. The other long
  lines are tables, front matter or the table at the end. This is cosmetic
  and no gate checks it.
