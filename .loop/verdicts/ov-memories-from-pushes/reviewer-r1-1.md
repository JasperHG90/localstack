---
type: verdict
title: 'Verdict: ov-memories-from-pushes reviewer round 1'
description: 'reviewer verdict for round 1 of ov-memories-from-pushes: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T13:22:58+00:00'
slug: ov-memories-from-pushes
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. sync.py writes the push manifest after the uploads and deletes. It lists only `.okf/**/*.md` without `index.md`, and each changed file carries a difflib diff against the bucket copy. The consumer queues a manifest from the file worker and sends it from one goroutine, in chunks of at most 70 KB, under the entities-only policy. Session ids are derived from sha, chunk and attempt. It resumes through the GET session and commit-task lookup and retries a failed task as a new attempt. My own stamp is green on every gate and command row. Two non-blocking doc findings remain. r8 (live push) is unverified: the apply has not run. Judged from the code and the fake, it would produce one committed session per chunk with URI-citing messages, without delaying file events.

## Checked

- `gate_stamp ov-memories-from-pushes`: green, fingerprint f19f28eb…. `pre_commit` and `cli_tests` passed, and so did rows r1 to r7 and r10 (r7: 13 Python tests plus the full Go suite through the justfile's pinned Go).
- Read the staged diff (`git diff --cached`, 29 files) and push.go, push_test.go and the fake OpenViking in full.
- r1 and r2: `test_push_manifest_lists_okf_changes_with_diffs` checks write order (the manifest comes after the delete and before or as the last state write), every field, the exact difflib diff, and that `.drawio`, `index.md` and `docs/` are left out. `test_push_manifest_skipped` covers input off, docs-only changes, index-only or drawio-only changes, and an index.md beside a real change. Both assert their fails_when.
- r3: TestPushSessionShape checks three session ids, one create each with the exact memory_policy, the exact framing as the first message, each file message whole and sent once, the size cap (with an over-cap file alone), one commit after the messages, and a URI built from the stored name for a path with a space.
- r4: TestPushSessionOnce covers a redelivered event plus catch-up, restarts after create, messages and commit (one create and one commit per session, no duplicate messages), reruns after and during a send (no reused ids), and a failed task becoming attempt 1 of that chunk only.
- r5: catch-up queues a lost manifest without sending itself. A failed create stays deferred until the backoff is due. A task that always fails stops after five distinct attempts.
- r6: TestPushDoesNotBlockFiles runs JetStream with a slow and a failing push. All 40 file writes land and every event is acked, the push included, while the push stays undelivered. The peak of concurrent session and task requests is at most 1. The push path calls OpenViking from one goroutine, one request at a time, through `send`'s MaxInFlight slots, so it holds at most one slot.
- Checked the client against the OpenViking 0.5.6 source in a local venv. `GET /api/v1/tasks?task_type&resource_id` returns a list. Session GET returns `message_count`, reloaded from messages.jsonl. A create of an existing id raises 409 ALREADY_EXISTS with "Session '…' already exists". The task tracker keeps completed tasks for 86,400 s and failed ones for 604,800 s, matching push.go's comment.
- Concurrency: queuePush, startPush, savePush and forget take the key lock. A newer ETag makes the in-flight sender's next savePush stale. Because `settled` treats `queued` as settled, redelivery does not re-queue a queued entry. RunPushes picks it up within a minute.
- r8 (judgment): unverified live. The code path and the fake support the outcome. Live confirmation of extraction, links and log timing waits on the operator's apply.
- r9 (judgment): yes. ADR 0063 is `status: draft` from kmctl. ADR 0020 gets only a dated Corrections line. The component page, the data.drawio consumer box and its arrows, the consumer README and summary.md describe the push path. A grep of `.okf/` and `docs/` found no remaining claim that nothing writes memories.
- Removal tests: allowing `docs/presentations/` as history is narrow and matches the existing ALLOWED pattern.
- No checklist lines were printed for this round.

## Findings

- f1 (docs, non-blocking): ADR 0063's "MUST NOT hold more than 70 KB" contradicts the designed single-oversize-message exception in the plan and in pushChunks. Add the exception to the bullet.
- f2 (nit, non-blocking): startPush's doc comment in push.go has a dangling half sentence.

## Notes

- sync.py reads each changed `.okf` file's old copy with one `aws s3api get-object` process. A 60 to 70 file push therefore adds that many CLI starts to CI, which the file's own comment says cost seconds each. The plan chose this approach, so this is not a finding.
- A run killed by the job timeout after a checkpoint loses those files from any manifest, because the next run no longer sees them as changed. This is an edge case the plan does not cover.
- summary.md also trimmed the ADR 0021 and 0022 lines, presumably to stay under the word budget. The meaning holds.
