---
type: verdict
title: 'Verdict: ov-memories-from-pushes plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of ov-memories-from-pushes: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:42:23+00:00'
slug: ov-memories-from-pushes
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round 1 findings are resolved. The manifest takes Markdown only (p1). Sessions are capped at 70 KB of message text and split by chunk, with session ids built from the sha, the chunk number and the attempt (p2). R1 and R2 are still settled by spikes 1, 2 and 4. One new mismatch is open (p3). The plan now sends several sessions for a big push. Yet the O2 title, the outcome paragraph and signed eval row r8 still demand exactly one session per sha. That would make the live check fail on a correct build. The fix is a revision, not a rethink.

## Checked

- Prior verdict plan-reviewer-r1-1: both findings checked against the revised prose and the eval rows. r1 and r2 now name Markdown only and leave out index.md. r3 tests the 70 KB cap and the rule that never splits one file's message. r4 tests the per-attempt session ids and the retry of a failed task.
- Spike folders 1, 2 and 4 (README, stdout, run.json): their evidence still answers R1 and R2 as the plan cites them.
- `.okf/` Markdown sizes: the largest non-index file is 62 KB (`.okf/components/openobserve.md`). No single file message goes past the 70 KB cap today.
- `applications/ov-sync-consumer/main.go` and `internal/consumer/openviking.go`: `POOL_SIZE` feeds `OV.MaxInFlight`, a channel of slots that limits OpenViking requests. The rate limiter is separate. So "outside the rate limiter, at most one of the POOL_SIZE slots" can be built as written.
- Problems, Goals and Outcomes against the prose: the needs, fixes and touches still match. The only mismatch is the count of sessions in O2's title (p3).

## Findings

- p1: resolved. The manifest is .okf/**/*.md only, without index.md, and r1 and r2 test it.
- p2: resolved. The 70 KB cap and the chunking are in O2 and r3. Today's largest file fits under the cap.
- p3: open. The plan now sends one session per chunk. The O2 title, the outcome paragraph and r8 ("more than one for the sha" fails) still say one session per push. So a large live push, which is common here, fails a signed row even when the build is correct. plan.split reads the wrong fact. Restate them as one committed session per chunk attempt and re-sign r8.

## Notes

These are for building, not findings. A failed extraction task may already have written some memories before the retry runs as a new attempt. Entity memories merge by name, so this most likely means churn rather than duplicates, but the live check should look for it. Retries of a chunk whose task always fails should stay under the record's pending backoff, so they do not open new sessions without limit.
