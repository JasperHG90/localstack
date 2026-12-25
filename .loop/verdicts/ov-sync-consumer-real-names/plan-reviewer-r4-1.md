---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names plan-reviewer round 4'
description: 'plan-reviewer verdict for round 4 of ov-sync-consumer-real-names: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-01T21:42:59+00:00'
slug: ov-sync-consumer-real-names
pass: plan-reviewer
round: 4
body_schema: verdict/1
---

## Summary

p5 is answered. A carried pending entry is now honoured only when
OpenViking's copy at the predicted location is not newer than the object, so
a renamed PDF that landed after a 500 is recorded delivered instead of being
sent again. r6b seeds that exact case and fails if it is sent. No other risk
could break the plan.

## Checked

- Migration paragraph (plan lines 48-62): the guard uses the same freshness
  test seed already uses when no entry exists (copySince in catchup.go), so it
  needs no new mechanism.
- The three cases a carried pending entry can meet: copy newer (landed
  upload) is recorded delivered; copy older (stale update that failed) is
  retried when due; copy absent is not newer, so it is sent. Each matches the
  intent, and copySince tells them apart.
- r6b now names the landed renamed upload with a matching pending entry in
  both its behavior and its fails_when. r3 and r8 are consistent with it.
- Facts against prose: P1 to P3, G1 and O1 to O3 still match the prose. The
  guard is inside O1's existing touches (catchup.go, record.go).

## Findings

- p1: resolved.
- p2: resolved.
- p3: resolved.
- p4: resolved.
- p5: resolved. The copySince guard on carried pending entries stops landed
  renamed uploads from being resent, and r6b covers the case.
