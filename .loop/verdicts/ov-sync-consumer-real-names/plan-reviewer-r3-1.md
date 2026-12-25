---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of ov-sync-consumer-real-names: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-01T21:41:41+00:00'
slug: ov-sync-consumer-real-names
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

p3 and p4 are answered. The carry-over adds a new hole: the old bucket's
pending entries include renamed PDFs that did land after a 500, since the old
consumer looked for stored files under the raw name. Carried into V2, seed
resends them once they are due, so each is parsed again (p5). This needs a
guard, not a rethink: before honouring a carried pending entry, check whether
OpenViking's copy at the predicted location is newer than the object.

## Checked

- record.go: Delivery carries ETag, outcome, failures and NotBefore, so the
  carry-over can keep the retry count and time as the plan says.
- catchup.go seed: an existing entry with a matching ETag that is not settled
  goes to repair. A carried pending entry that is due is sent with no
  freshness check. With no entry, seed records the key delivered only when
  copySince says OpenViking's copy is newer than the object.
- consumer.go Apply and upload: Apply checks only the record, then sends.
  upload's storedSince lists the folder at the URI it was given. In the old
  consumer that was the raw name, so a renamed PDF that stored files after a
  500 was recorded as a failure (pending) with the current ETag. That is the
  case the Intent names ("left pending entries for uploads that did land").
- The stale-update case p3 described has OpenViking's copy older than the
  object, while the landed renamed upload has it newer. copySince tells them
  apart, so one guard fixes both.
- Bucket name: grep finds OV_SYNC_DELIVERED in stream.go, nats.md, the
  component page and decision 0039. All but the decision are now in touches.
- Facts against prose: P1 to P3, G1 and O1 to O3 match the prose. The
  migration paragraph and r6b now describe the pending carry-over.

## Findings

- p1: resolved.
- p2: resolved.
- p3: resolved. The matching pending entries are carried over, and seed's
  pending-and-due path retries them.
- p4: resolved. Touches name every place that names the bucket.
- p5: open. Carried pending entries for renamed uploads that did land are
  resent, so those PDFs are parsed again. The plan needs a copySince guard,
  and r6b needs to cover the case.

## Notes

This is the last round before the cap. The fix fits in one sentence in the
migration paragraph and one clause in r6b. Without the fix the cost is one
extra parse per still-pending renamed PDF, and r8 would fail.
