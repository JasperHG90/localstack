---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of ov-sync-consumer-real-names: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-01T21:37:30+00:00'
slug: ov-sync-consumer-real-names
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up. Porting OpenViking's naming rule to Go is the right
call, because catch-up has to predict where a key should be even when it never
sent that key. The spike settles R1: 52 of 52 locations predicted, the
responses report the stored location, and ls, stat and DELETE take names as
sent. Two gaps could still break the plan. First, nothing moves the state the
old consumer left onto the new addressing (p1). With the record trusted as it
stands, renamed content that was already deleted stays gone for good, and no
test would notice. Second, the plan does not pin the upload's file name, so
the obvious port drops `.pdf` from the truncated PDF names (p2).

## Checked

- Spike 1: README outcome, stdout.txt (result table, collisions, ghost runs
  B1 to B4), run.json (exit 0, truncated stdout, per-key detail cut but
  summary `mismatch: 0`), and drive.py: it sends the raw `to` and the raw base
  name, and checks its predictions against the server's own
  `normalize_storage_target_uri`. This settles R1.
- mapping.go: Resolve builds the URI from the raw `rest`. isJunk lacks
  `.claude`, `.terraform`, `.jsonl` and `.log`.
- catchup.go: `want` is keyed by URI and silently overwrites when two keys
  collide. repair() trusts a settled record over what is absent in
  OpenViking. removeFile and removeStale map a URI back to a key with
  `prefix + TrimPrefix(uri, root)`. That inverse breaks for renamed names, and
  it is how the old consumer deleted renamed text files.
- consumer.go: upload() uses base(uri) as the file name. storedSince gives the
  500-that-stored check, which works once the folder is right. Ghost handling
  in removeIfEmpty fails on "still listed after its delete".
- record.go: Delivery has no location field. record.go is in O1's touches, so
  that change is planned.
- services.tf mapping: two prefixes, each with its own root, so no
  collision across prefixes is possible today.
- Facts against prose: P1 to P3, G1 and O1 to O3 match the intent. Each
  outcome can ship alone (O1's replay passes without O3, and O2 is a separate
  removeIfEmpty and catch-up change). `fixes` and `touches` match what the
  prose says changes. No facts mismatch found.
- Eval rows r1 to r8: none covers the record or OpenViking state left by the
  old consumer (p1).

## Findings

- p1: no migration for existing record entries and OpenViking content. A
  delivered entry for content the old consumer deleted is never sent again,
  and the replay test starts from empty state, so it cannot show this.
- p2: the upload's file name is not pinned. Taking it from the predicted URI
  drops the extension of names cut to 50 characters, and the spike proved
  parsing only with raw names.

## Notes

These are not findings: building will answer them.

- Golden table: checked-in testdata is enough. Include the generator script
  and all 1361 real keys, plus names that test Python and Go differences:
  truncation counts code points in Python but bytes in Go's `len`, and
  Python's `isspace` and `\w` differ from Go's `unicode.IsSpace` (for example
  U+001C to U+001F, U+00A0, U+3000).
- Replay fake: it may use the Go port, because the golden table proves the
  port matches OpenViking. The test is circular only if the fake also
  normalizes ls, stat or DELETE. It must rewrite names only on add `to` and
  write `uri`, so that a missed site shows up as a miss.
- Collisions: "the second" needs a fixed order across the event path and
  catch-up (for example, the key whose record already holds the location
  wins). Decide what happens when the first key leaves the bucket. No real
  keys collide today.
- Junk filter: already delivered `.jsonl` and `.log` folders leave `want`,
  so removeStale deletes them once and they become ghosts. Their record
  entries stay `delivered` until the keys leave the bucket. That is harmless.
