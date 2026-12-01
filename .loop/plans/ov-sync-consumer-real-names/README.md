---
type: plan
title: 'Plan: ov-sync-consumer-real-names'
description: Make ov-sync-consumer address every file where OpenViking actually stores it, never delete what the record shows delivered, treat every emptied folder as gone, and filter .claude, .terraform, jsonl and log files, proven by replaying the real bucket's key names.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:20:06+00:00'
slug: ov-sync-consumer-real-names
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# ov-sync-consumer-real-names

Relayed from: ov-sync-consumer-catchup-loop, whose deployed consumer showed these faults on 2026-12-01 (operator's consumer logs).

## Intent

The deployed consumer (`applications/ov-sync-consumer/`) addresses a file by
the bucket key's name. OpenViking 0.5.6 rewrites any path segment that holds
whitespace before storing it (spike:ov-sync-consumer-real-names/1:
`normalize_storage_target_uri` and `VikingURI.sanitize_segment`: characters
outside letters, digits, `.`, `-`, `_` become `_`, runs merge, `_` and `.`
are stripped from the ends, the segment is cut to 50 characters). 23 of the
1361 real keys change. So the consumer looked for a stored upload under the
wrong name, counted a 500 that had stored files as a failure and parsed the
same PDF again, and catch-up saw the renamed folder as stale and deleted
delivered content. fs/ls, stat and DELETE take the URI as sent, so a delete by
the raw name removes nothing. Separately, every recursively deleted folder
stays listed as an empty ghost, text folders included, and the text-folder
case fails catch-up every pass. And `.claude/`, `.terraform/`, `*.jsonl` and
`*.log` files reached OpenViking (operator, 2026-12-01: never send them).

Change:

- Addressing: the consumer maps a key to its OpenViking URI with a Go port
  of OpenViking's rule, so every write, upload, listing, stat and delete uses
  the URI OpenViking stores. The add response's `result.root_uri` and the
  write response's `result.uri` are checked against it; a mismatch is logged
  and the response's location is recorded.
- Upload names: `to` is the predicted folder, while the temp_upload file
  name and `source_name` stay the raw key's base name, so a 50-character cut
  never strips the extension OpenViking's parser chooses by.
- Migration: the old consumer deleted renamed folders and renamed text files
  while its record still says delivered, and left pending entries for uploads
  that did land. The consumer moves to a new record bucket,
  `OV_SYNC_DELIVERED_V2`, and its first pass seeds that record from what
  OpenViking holds at the predicted locations: content still there is
  recorded delivered without a send, content that is gone is sent once. The
  one thing taken from the old bucket, once, at the first start: its
  `pending` entries whose ETag matches the current object, with their failure
  count and retry time, so a failed update over an older copy (whose event
  was already acked) is still retried. A carried entry is honoured only when
  OpenViking's copy at the predicted location is not newer than the object;
  a newer copy means that upload landed (the renamed-PDF 500 case), so the
  key is recorded delivered and not sent. Nothing else is read from it. The old
  bucket is left in place for rollback and deleted in a follow-up once the
  after-redeploy check passes.
- Collisions: two keys that map to one URI are not both sent; the second is
  recorded as a collision and logged, so neither replaces the other.
- No delete of delivered content: catch-up never deletes a folder or file
  that is the recorded location of a key still in the bucket.
- Ghosts: any folder with no files, upload or text, counts as gone and is
  not deleted again; emptying a text folder no longer fails the pass.
- Filter: `.claude/` and `.terraform/` paths, `*.jsonl` and `*.log` files
  join the junk filter, and existing copies are removed once.
- Proof before it runs again: a replay test feeds all 1361 real key names
  (from the delivery record) through the consumer against the fake
  OpenViking, which applies the same rule, and requires two later catch-up
  passes with zero changing calls; the Go port is checked against a golden
  table generated from OpenViking's own Python function.

It worked when, after redeploy, two catch-up passes on an unchanged bucket
change nothing in OpenViking and the renamed PDFs stay delivered.

## Problems

- P1: The consumer addresses files by the raw key name, but OpenViking stores names with whitespace under a rewritten name, so the consumer misses stored uploads, resends them and deletes their renamed folders.
- P2: Recursively deleted folders stay listed as empty ghosts, and the text-folder case fails catch-up on every pass.
- P3: Files the operator never wants in OpenViking (.claude, .terraform, jsonl, log) are sent.

## Goals

- G1: The consumer acts on the exact URIs OpenViking holds, never destroys delivered content, and a catch-up pass over the real, unchanged bucket costs nothing.

## Outcomes

### O1: Keys map to OpenViking's stored URI, collisions are refused, and recorded locations are never deleted
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/internal/consumer/record.go`, `applications/ov-sync-consumer/internal/stream/stream.go`, `applications/ov-sync-consumer/main.go`, `docs/reference/nats.md`, `.okf/components/ov-sync-consumer.md`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`, `new:applications/ov-sync-consumer/internal/consumer/testdata/sanitize_golden.json`, `new:applications/ov-sync-consumer/internal/consumer/testdata/real_keys.txt`
- checked by: a golden-table test of the Go port against OpenViking's Python function, a replay test over all real key names requiring zero changing calls on the second and third pass, a migration test seeded with the production state, a test that the upload keeps the raw file name, and a test that catch-up never deletes a recorded location
- seen by: operator

### O2: Every emptied folder counts as gone
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`
- checked by: a test that a text folder left as a ghost is neither deleted again nor fails the pass
- seen by: operator

### O3: .claude, .terraform, jsonl and log files are filtered and existing copies removed once
- kind: behaviour
- goal: G1
- fixes: P3
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `.okf/components/ov-sync-consumer.md`, `docs/reference/openviking.md`
- checked by: the junk-filter test extended with these paths
- seen by: operator

## Could invalidate this plan

- R1: OpenViking's naming rule might not be knowable or stable enough to predict. Settled by spike:ov-sync-consumer-real-names/1: the rule is in OpenViking's openviking/utils/path_safety.py and openviking_cli/utils/uri.py, it predicted 52 of 52 locations including all 23 changed real keys, and both responses report the stored location.
