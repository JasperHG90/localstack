---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of ov-sync-consumer-real-names: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-01T21:39:59+00:00'
slug: ov-sync-consumer-real-names
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Both round-1 findings are answered. The bucket move to OV_SYNC_DELIVERED_V2
is sound for present-and-current content and for deleted content. It does
drop one state the old record carried: a pending retry of a key whose
OpenViking copy is older than the object. The event for that version was
already acked, and seed leaves such keys for an event that will never come
(p3). O1's touches also miss stream.go, which holds the bucket name (p4).

## Checked

- catchup.go seed and copySince: with no record entry, a present key is
  recorded only when OpenViking's copy is from a later second than the
  object. Otherwise nothing happens: no record, no send. repair runs only
  for absent keys.
- consumer.go handle and deferSend: a failed send is recorded as pending and
  the event is DoubleAcked, so the record is the only memory of that
  version.
- Renamed PDFs that the old consumer kept retrying after a 500: each retry
  stored files under the renamed folder, so those copies are newer than the
  object, and seed records them delivered without a send. That matches the
  plan's claim.
- Renamed folders and text files that the old catch-up deleted: they are
  absent, so repair sends them once against an empty record. That matches.
- The upload contract (p2) and the r3 extension. r1's golden table now covers
  all 1361 keys and the Python and Go differences.
- Facts against prose: P1 to P3, G1 and O1 to O3 still match, apart from the
  touches gap in p4. There are no NATS ACLs on KV names in deployments/, so
  the new bucket needs no permission change.

## Findings

- p1: resolved. The V2 bucket seeds from what OpenViking holds.
- p2: resolved. The raw file name is pinned, and r3 tests it.
- p3: the bucket move drops pending retries of present-but-stale keys, and
  no path ever delivers them.
- p4: O1's touches leave out stream.go and the docs that name the bucket.

## Notes

The old KV bucket:

Do not delete it in this ticket. Its 16 MB cap and roughly 1361 small
entries cost nothing. It is the only source for the pending entries in p3,
if the fix carries them over. It also keeps a rollback to the old image
possible. Delete it in a follow-up once r8 is confirmed after redeploy. If
the plan wants deletion here, it must happen after the first V2 pass, and
the plan has to say so.
