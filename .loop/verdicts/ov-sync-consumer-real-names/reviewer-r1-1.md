---
type: verdict
title: 'Verdict: ov-sync-consumer-real-names reviewer round 1'
description: 'reviewer verdict for round 1 of ov-sync-consumer-real-names: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-02T08:29:32+00:00'
slug: ov-sync-consumer-real-names
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The code change is sound and I could not break it. The Go port matches
OpenViking on every code point. Every URI goes through Resolve, and so
through StorageURI. Collisions, ghosts, the junk filter and the carry-over
behave as the plan says, and the eval rows fail when I break the behavior
they guard. One thing blocks: the reason for anonymizing real_keys.txt (a
public repo) is undone by this ticket's own spike, event and plan-verdict
files. They still hold the real client and ticket names, in commits that
have not been pushed yet. Scrub them before main is pushed. The other two
findings are small.

## Checked

- Gates: `loopctl gate stamp` from the worktree gave `stamp green:
  081310da2eae8f972547a42f13effcaa7375f95a80e0cbc61b553f7cc9750357`, with
  pre_commit, cli_tests and rows r1, r2, r3, r4, r5, r6, r6b and r7 all
  passing.
- (1) URI construction: grep shows `root + rest` only in `Resolve`, which
  applies `StorageURI`. Every lock, write, upload `to`, ls/stat via
  copySince/newestFile, delete, the catch-up `byURI`/`claimed` sets,
  `mapsTo`, `sameURI`, `forget` and `CarryOver` use Resolve's result or the
  recorded location. I found no raw-key URI.
- Port correctness, beyond the golden table: I ran OpenViking's own
  `VikingURI.sanitize_segment` and `str.isspace` in
  ghcr.io/jasperhg90/openviking:v0.5.6-2 over all 0x110000 code points, then
  compared Go's `sanitizeSegment` and `isPySpace` against the result in a
  scratch copy. There were 0 mismatches. I read `normalize_storage_target_uri`,
  `validate_safe_viking_uri_path`, `sanitize_relative_viking_path`,
  `_reject_encoded_path_escape` and `_windows_reserved_stem` in the image, and
  the port follows each one, including the order of strip, cut, device check
  and `unnamed`. The builder's claim of an exhaustive match is backed only
  by the generated table, not by a committed test. My run supports the claim.
- (2) Replay circularity: the fake applies `stored()` only in `write` (uri)
  and `addResource` (to). ls, stat and DELETE take the URI as sent. The
  replay test asserts first-pass delivery per key and zero changing calls on
  passes 2 and 3.
- Mutations, each in a scratch copy, never the worktree: raw URI in Resolve
  fails r2 and r3. Dropping the ghost check fails r5. Dropping the carried
  guard, the ETag-match guard or the run-once mark each fails r6b. Owner
  always byte-first, no collision check, or no `others` branch in removeKey
  each fails r4. Not claiming the recorded location, or uploading under the
  cut name, fails r3. Dropping `.jsonl` from the junk list fails r6 and r2.
  Changing the cut to 49 or dropping U+001C-U+001F fails r1. Only the
  removeKey location mutation survived (f2).
- (3) Migration: `CarryOver` takes only `pending` entries whose key is
  mapped, has no V2 entry and whose current ETag matches. It writes the mark
  after the loop, so a crash reruns it safely, because keys already in V2
  are skipped. The mark key is base64url-encoded by KVRecord and starts with
  NUL, so it falls under no prefix and prune skips it. `Apply` honours a
  carried entry only after `copySince` says the copy is not newer. A failure
  drops `Carried`, since afterFailure builds a fresh entry. main.go runs it
  before Run and catch-up start.
- (4) Collisions: both paths use `owner` under the lock on the shared URI.
  The holder keeps the URI whatever the arrival order. When a colliding key
  leaves, nothing is deleted. When the owner leaves, its file stays, the
  collision entry is never `settled`, and the next catch-up `seed` gets a
  repair and sends once. TestCollidingKeysRefused walks every one of these
  steps.
- (5) Cost: catch-up finds collisions from its in-memory listing at no extra
  cost. `sameURI` runs one ListObjects per unsettled Apply and per removeKey:
  one page of at most about 600 keys per prefix, against local SeaweedFS,
  not OpenViking, so `Limit` is untouched. I accept that, and ADR 0040
  states it.
- (6) Privacy: grepping the staged diff for the listed terms finds nothing,
  and the worktree has no untracked files. In real_keys.txt every ASCII run
  is replaced, there is no non-ASCII text, and every last segment keeps only
  a clean extension. anonymize_keys.py embeds only public names: the junk
  directories, the three public repos and the owner. The ticket's committed
  .loop artifacts are not clean (f1).
- (7) Docs: nats.md, openviking.md, the component page and draft ADR 0040
  match the code, except the class wording in f3. kmctl check passed inside
  r7.
- r8 is post-deploy and judgment-only. It was not judged this round.

## Findings

- f1 (blocking): the private names are in
  `.loop/spikes/ov-sync-consumer-real-names/1/{files/drive.py,stdout.txt,README.md}`,
  `.loop/events/ov-sync-consumer-real-names/findings.jsonl` and
  `.loop/verdicts/ov-sync-consumer-real-names/plan-reviewer-r1-1.json`. They
  are in local-only commits on main. The fix needs the operator: rewrite
  those artifacts, and the commits that hold them, with the same
  pseudo-words before anything is pushed. Editing the files in a later
  commit would leave the names in history.
- f2: add a case to TestResponseLocationRecorded (or a sibling test) that
  deletes the relocated keys and asserts the deletes hit `txtAt` and `pdfAt`.
- f3: one-line wording fix on the component page.

## Notes

- A collision between an upload and a text key is possible when two long
  names share their first 50 cleaned characters and differ only in
  extension. If the upload owner leaves, catch-up then writes text over a
  folder, which fails until `failed`. It is rare and not covered by the
  ADR's "sends the next key over it once".
- `carryOver` in main.go retries forever, so an unreadable old bucket keeps
  the consumer from starting. The code comment states this deliberately.
- anonymize_keys.py replaces only ASCII runs. A future list with accented
  names would keep those letters. Today's list has none.
- The repo already has `ollama-(globex|acme)` in
  deployments/infrastructure/services/grafana/alert-rules.yaml on origin.
  This ticket did not add it, but the operator may want to know.
