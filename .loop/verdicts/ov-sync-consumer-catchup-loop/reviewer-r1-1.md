---
type: verdict
title: 'Verdict: ov-sync-consumer-catchup-loop reviewer round 1'
description: 'reviewer verdict for round 1 of ov-sync-consumer-catchup-loop: reject.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T22:30:11+00:00'
slug: ov-sync-consumer-catchup-loop
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The steady-state fix holds. I found no path that makes a changing OpenViking call on an unchanged bucket. Every send happens under the key lock after reading the record. Upload folders are owned whole, ghosts count as gone, and the first pass seeds without sending. The gates and every row are green.

The delivery record's failure policy is wrong in both directions. On the event path it gives up for good on transient failures, so files OpenViking never accepted are lost (f1). On the catch-up path it never gives up on a send that fails with nothing stored (f2). f1 follows the plan's record contract and row r2 word for word, so the contract itself must change: the operator has to pick a bounded-retry policy, for example a per-version attempt count or a retry-after time kept in the record, shared by both paths. Hence reject.

## Checked

- `loopctl gate stamp` from the worktree: pre_commit pass, cli_tests pass, rows r1 to r6 pass, "stamp green: b76652375f46975fb69044d21109eae94f65e2c08bb328ab819d1b392f449f6d".
- I read all of catchup.go, consumer.go, record.go, the mapping.go, openviking.go and stream.go diffs, main.go, and the tests behind each row.
- Steady state (brief point 1). A present key goes to `seed`, which makes reads only and returns at once when an entry exists. A missing key goes to `repair`, which skips when the record holds that ETag. `removeUnwanted` never looks inside a wanted upload folder, leaves a ghost unfilled so it is not deleted again, and spares summaries. `prune` deletes only record entries for keys the bucket lacks. A recorded refused, skipped, failed or delivered version that OpenViking does not hold is skipped by the record. No changing call remains.
- Dead letter (brief point 2). handle() records `failed` for any `versionError`, which includes errLockBusy, connection errors and 5xx. main.go puts 20 tries at about 8 minutes. The component page says a folder lock "can stay held for minutes" and that the first 189-file sync hit it dozens of times. Raised as f1.
- Identical-bytes re-add (brief point 3). A redelivered or repeated event for a version already handled stops at the record check in Apply, before any OpenViking call. The re-add happens only when there is no entry: a crash between the add and `remember`, a failed record Put, or a key seed declined. Then a 200 records delivered. An error gives event retries, bounded by MaxTries and then recorded failed. Catch-up never re-adds a present key. So there is no loop, only the bounded case.
- Catch-up's own failures (brief point 4). These are never recorded, so the send is retried every pass. Raised as f2.
- p1 to p9. p1, p2, p4 and p5 match the code. p3: TestCatchUpRacesEvent runs both lock orders, and the record check under the lock closes the race. p6 concerns the plan only. p7: storedSince requires modTime at or after the add's start second, and the add waits past the newest file's second (TestFailedUpdateRetried, TestFailedUpdateSameSecond). p9: the upload streams. p8: partly open, see f2.
- Streaming (brief point 6). The Content-Length is the multipart frame plus size, with the body framed between the frame's head and its closing boundary. `head` is read from the same object, so MultiReader(head, obj) yields exactly size bytes. net/http refuses a body that does not match the declared length. TestUploadStreams holds the S3 body until temp_upload arrives, and the fake checks the bytes exactly.
- KV bucket: CreateOrUpdateKeyValue with file storage, history 1 and 16 MB, created before catch-up and Run start, retried until NATS answers. Keys are base64url, and TestKVRecord covers a key with non-ASCII characters and spaces.
- In-progress acks: keepAlive wraps all of HandleEvent, including the wait on the key lock, at AckWait/3. TestSlowAddSendsInProgress covers both cases with AckWait at 1 s.
- Junk filter: it checks the directory parts below the mapped prefix and the last name, matching the plan's list. Resolve refuses junk, so catch-up deletes an existing copy once (a file, or a recursive delete of a stale folder) and its ghost is not deleted again.
- Gate tooling (brief point 5). go_named_tests.sh anchors `-run ^(..)$` and then requires a top-level `--- PASS: NAME ` line for each name, so a missing, skipped or failing name fails the gate. The hook is manual-stage, always_run, on the pinned Go. The justfile recipe passes GO_TEST_RUN.
- Rows. r1: three passes with a restart before the third, zero changes and the same tree. r2: each named test asserts its fails_when, including the dead-lettered subtest, which pins the behaviour f1 rejects. r3, r4, r5: their assertions match the fails_when text. r4 also checks that the upload timeout is at least 10 minutes and above 150 s. r7 is post-deploy judgment and was not judged here.
- Docs: docs/reference/openviking.md and nats.md match the code. ADR 0030 is marked deprecated with a pointer to 0039. ADR 0039 is a draft: see f3.

## Findings

- f1 (contract, blocking, invalidates the plan, row r2). After 20 tries over about 8 minutes, `handle` records `failed`, and `repair` and `Apply` then skip that ETag for good. Here is a likely sequence. A bulk push lands while OpenViking holds a folder lock for 10 minutes, or OpenViking restarts. Every event in that window dead-letters. Those files never reach OpenViking until someone edits them, and catch-up, the repair mechanism, skips them. A replay from `ovsync.dead` is a no-op too. The plan says "failed (the event dead-lettered) ... failing versions end" and r2 says a "dead-lettered version is not sent again", so a fix that serves the operator's intent contradicts the signed contract. Suggested direction for the operator: give up only on a version OpenViking answered definitively, or keep an attempt count and next-retry time per version, so transient failures come back on a later catch-up pass with a cap.
- f2 (bug, blocking). Catch-up's `repair` returns the send error, and nothing records it. A permanent 5xx that stores nothing, on a type the spikes did not try, repeats every 15 minutes forever. Plan finding p8 asked exactly this, and round 3 of plan review was skipped. Fix it together with f1: the same bounded record of attempts should cover sends from both paths.
- f3 (docs, not blocking). ADR 0039's Consequences bullet on modTime is out of date now that spike 5 exists. Cite spike 5, add the identical re-add behaviour, and widen the dead-letter bullet to any outage longer than about eight minutes.

## Notes

- One-time migration. Keys of types that used to be written as text and are now routed to upload (`.sh`, `.svg`, files with no extension, `.gitignore`) sit as plain files at D/name. On the first pass they are not present as upload folders, so they are re-sent once in the new form. This is expected and bounded, but r7's flat counts should be read starting from the second pass.
- TestUploadStreams only asserts Content-Length greater than the body size. net/http and the exact-bytes check together make that enough.
- seed walks every present upload folder that has no record entry on every pass: reads only, no OpenViking change.
