---
type: verdict
title: 'Verdict: ov-sync-consumer-catchup-loop reviewer round 2'
description: 'reviewer verdict for round 2 of ov-sync-consumer-catchup-loop: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-01T08:48:40+00:00'
slug: ov-sync-consumer-catchup-loop
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1, f2 and f3 are fixed. A failed send now records `pending` with the operator's 15 min, 1 h, 6 h and 24 h waits, on both paths, under the key lock, and the 5th failure is final. A dead letter records `pending` and never overwrites a final outcome. The steady state still holds: a pending key that is not due makes no OpenViking call, and each send either settles the version or adds one failure, so no version gets more than five sends while the record works. One gap is left. The branch that makes catch-up resend a present key that is pending and due has no test (f4). The code is right, and the fix is a plain test, so this round's verdict is fix.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit pass, cli_tests pass, rows r1 to r6 and r5b pass, "stamp green: e6b7ab51a9245cd0905122b1c458d8bcf5895e2ec66a7535eb1cb99f0c7f1fd2". That matches the round's bound fingerprint.
- I read record.go, consumer.go and catchup.go in full, plus isRefusal in openviking.go. isRefusal leaves out 401, 403, 404, 408, 409 and 429, as the operator chose.
- f1. `handle` acks `errDeferred`. Only a `versionError`, which comes up when the record could not take the failure, reaches the dead-letter path, and there `recordFailureLocked` records the failure under the key lock. `recordFailure` keeps a final outcome for the same ETag (consumer.go:362). I proved that guard is tested: with it disabled in a scratch copy, TestDeadLetterLeavesPending fails with "a late dead letter overwrote the delivery".
- f2. `repair` goes through `Apply`, which records its own failure through `deferSend` and treats `errDeferred` as the end of the pass for that key. TestCatchUpRecordsOwnFailure covers a 5xx write and a held-lock add, with no resend on the passes before the key is due.
- f3. The ADR 0039 consequences now cite spike 5, describe the identical re-add, and replace the dead-letter bullet with the five-sends-over-31-hours bullet plus the 15-minute delay. The component page, docs/reference/nats.md and the code all say the same thing.
- Steady state. `settled` is true for every outcome except pending, and for pending until NotBefore. `repair` and `seed` check it before any OpenViking call, and `Apply` checks it again under the lock before `send`. `afterFailure` counts from 1 on a new ETag and turns the 5th failure into `failed`. A send cut short by shutdown is not counted, so restarts are its only bound.
- r5b tests. TestPendingVersionBacksOff gives each wait a check one second early and one when due, alternating catch-up and the event path. TestFifthFailureIsFinal checks five writes, `failed`, no send after 1000 h, and a fresh start on a new ETag. TestDeadLetterLeavesPending covers both an acked failure and a real dead letter. The tests carry their own copy of the backoff values, so a change to `retryAfter` fails them.
- Changed old tests. TestConsumerRetriesThenDeadLetters now drives JetStream retries through record Get failures. That still covers bounded retries, retry until success and one dead letter, and those are the only failures JetStream retries now. TestLockConflictLogsBusy now checks pending at +15 min, delivery by catch-up once due, and one INFO line with no WARN. TestOtherConflictFails keeps the WARN check, and the dropped subtest asserted the old JetStream-retry behaviour. TestFailedUpdateRetried and TestFailedUpdateSameSecond still assert that a failed update over the old files is not taken as delivered, then deliver v2 once due, with no third add. TestRecordedVersionNotResent's failed subtest now seeds a `failed` entry. I found no coverage lost that still matters, apart from f4.
- Mutation in a scratch copy under /tmp: with `seed`'s pending-and-due branch disabled, `go test ./internal/consumer/` passes. Raised as f4.

## Findings

- f1 resolved. consumer.go:175-189 acks a deferred send, and a dead letter records `pending` through `recordFailureLocked`. The plan's delivery-record bullet and r5b now carry this contract.
- f2 resolved. catchup.go:88-100 `repair` goes through `Apply`, whose `deferSend` records the failure. Later passes skip the key until it is due.
- f3 resolved. The ADR 0039 Consequences now cite spike 5, cover the identical re-add, and state the five-sends limit and the 15-minute delay.
- f4 open, test-mismatch, not blocking. catchup.go:116 is the only path that retries a failed update of a key OpenViking already holds once its event is acked. Without that branch the update is lost until the next edit, which is the loss f1 was about, now limited to updates. Every r5b test uses a key whose send never landed, so `repair` handles it, and TestFailedUpdateRetried retries through the event path. Add a case, ideally to a test r5b names, where an update over an existing upload folder fails, the event is acked, and a catch-up pass after 15 minutes delivers v2 with exactly one more add. Not blocking because the code is right and the fix is one test.

## Notes

- Busy folder lock as a failure (brief point). This matches the operator's choice and the signed r5b, which names a held lock as a temporary failure, so the code does not contradict the eval. In practice a file that meets the lock waits 15 to 30 minutes, because catch-up runs every 15 minutes and the acked event does not come back. A bulk push like the first 189-file sync could leave dozens of files waiting that long. To turn `failed`, a version must meet the lock on five sends spread over 31 hours, which only a lock held for days would cause. A busy delete of the old plain-file copy before an upload counts the same way. The ADR states the 15-minute cost.
- The five-send limit assumes the record takes writes. If Get works but Put fails, for example once the 16 MB KV bucket is full, `deferSend` returns a `versionError`. JetStream then resends up to MaxTries (20) times, and catch-up resends on every pass. TestDeadLetterLeavesPending shows two adds recorded as one failure. This is rare and worth a log alert at most.
- Some failures happen before any send: a bucket GET error, or a record Get error. These still dead-letter without a record entry. For a new key, catch-up repairs it. For an update to a present key, the update waits for the next event. That is the documented limit "a lost update to a key both sides hold waits for the next event", and it is not new in this round.
- A dead letter that records a stale ETag after catch-up delivered a newer one would overwrite that entry and cause one extra send. This needs the record to fail first, so it is rare and the cost is bounded.
- .okf/components/ov-sync-consumer.md lines 187-188 and 230 run past 80 columns.
