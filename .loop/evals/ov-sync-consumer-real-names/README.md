---
type: eval
title: 'Eval: ov-sync-consumer-real-names'
description: 'Definition of done for ov-sync-consumer-real-names: 9 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-12-01T21:42:05+00:00'
slug: ov-sync-consumer-real-names
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 2d95d7b42e44c5737d08a95dca2ab2f2ad0994cf280d0be45cc8e8a238aed865
  at: '2026-12-01T21:42:05+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the Go port of OpenViking's storage name rule gives the same URI as OpenViking's own normalize_storage_target_uri for every name in a golden table generated from the Python function, covering all 1361 real keys, characters where Python and Go differ (code-point length, Unicode whitespace such as U+00A0 and U+3000, word characters), folder segments with spaces, 50-character cuts, device names and names without whitespace
  Fails when: any golden name maps to a different URI, or the table was not generated from OpenViking's function
- r2: a replay of all real bucket key names through the consumer against a fake OpenViking that applies the same rule delivers every non-junk, non-blank key on the first pass and makes zero writes, uploads and deletes on the second and third pass
  Fails when: the first pass misses a key, or the second or third pass makes any changing OpenViking call
- r3: catch-up never deletes a file or folder that is the recorded location of a key still in the bucket, including a renamed upload folder; an upload whose add returns 500 but stored files under the renamed folder is recorded delivered; the response's location is recorded; the upload's file name and source_name are the raw key's base name with its extension
  Fails when: a renamed folder of a delivered key is deleted, a 500 that stored files under the renamed folder counts as a failure, or the recorded location differs from the response's, or the upload sends a cut name without the extension
- r4: two keys mapping to one stored URI are not both sent: the second is recorded as a collision and logged, and neither replaces the other
  Fails when: both keys are sent, or the earlier key's content is replaced
- r5: any folder with no files, text or upload, counts as gone: emptying a text folder that stays listed does not fail the pass and is not deleted again
  Fails when: the pass fails on a ghost text folder, or a ghost is deleted on a later pass
- r6: paths under .claude/ or .terraform/ and files ending .jsonl or .log are never sent and existing copies in OpenViking are deleted once
  Fails when: any such path reaches OpenViking or an existing copy survives a pass
- r6b: migration from the production state: with the old record bucket holding stale delivered entries and pending entries, and the fake OpenViking holding renamed content for some keys, deleted content for others, a present-but-stale copy whose update failed, ghosts and junk copies, the first start copies only the old pending entries whose ETag matches the current object into the new bucket, the first pass records present renamed content as delivered without sending it, sends deleted content once, retries the stale key when its carried retry time is due, records as delivered without a send a renamed upload that landed (copy newer than the object) despite its matching pending entry, removes junk once, and the second pass makes zero changing calls
  Fails when: present renamed content is sent again, deleted content is not restored, the stale key's update is never delivered, a landed renamed upload with a matching pending entry is sent again, anything other than matching pending entries is taken from the old bucket, junk survives, or the second pass makes a changing call
- r7: repo hooks, the full Go suite, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r8 (judgment): after redeploy, two catch-up passes on an unchanged bucket leave OpenViking's ContentWrite and AddResource counts flat, the renamed PDFs stay delivered, and Bifrost shows no repeated description
  Fails when: the counts rise across two passes, a renamed PDF is deleted or re-parsed, or an image or document is described twice
