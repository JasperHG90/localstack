---
type: eval
title: 'Eval: ov-sync-consumer-catchup-loop'
description: 'Definition of done for ov-sync-consumer-catchup-loop: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:20:08+00:00'
slug: ov-sync-consumer-catchup-loop
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 7f565f04b9392618eea3b305936fae1fc010b3fb311d00ce8778e9af253680f4
  at: '2026-11-30T21:20:08+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: catch-up over an unchanged bucket makes no OpenViking call that changes anything: after a first pass delivers text, a tiled image, a small image, a PDF, a zip, .html, .csv, .drawio, a blank file, a dotted folder (.okf) and a folder without an extension holding text, a second and third pass make zero writes, uploads and deletes, and never delete a tile, preview or converted file inside an accepted D/name
  Fails when: the second or third pass makes any content/write, temp_upload, add resource or delete call, the first pass misses a non-blank file, or any file inside an accepted D/name is deleted
- r2: routing by type: text content/write accepts is written, every other non-blank object is uploaded into D/name, a blank object reaches nothing; a version OpenViking refused with a 4xx is recorded by key and ETag and not sent again by catch-up or the event path, and a new ETag is tried once
  Fails when: a PDF, .html, .csv, .drawio or other non-text object is written or skipped, an accepted text type is uploaded, a blank object reaches OpenViking, or a refused version is sent a second time
- r3: a ghost D/name with no files counts as gone, a folder whose name looks like a file is judged by its contents, and a folder with no wanted URI below it is deleted once
  Fails when: a ghost is deleted on more than one pass, a dotted or extensionless folder of wanted text is deleted, or a stale folder with files survives a pass
- r4: one add per version: a client timeout during an add the fake completes, a 500 that stores files, and catch-up racing an in-flight event for the same new key each cause exactly one add, the event is acked, and in-progress acks keep JetStream from redelivering a slow add
  Fails when: any of those cases makes a second add or leaves the event to be retried or dead-lettered, or the upload client timeout is 150 s or less
- r5: a NoSuchKey event for an uploaded key deletes D/name recursively once, including a tiled image's folder, and acks
  Fails when: the event path issues a non-recursive delete on D/name, retries, dead-letters, or deletes a ghost again
- r6: repo hooks (go vet and the full Go suite included), the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r7 (judgment): after the new image is pushed and only the consumer is re-applied, catch-up runs, then OpenViking's ContentWrite and AddResource counts stay flat across two passes with no bucket change, Bifrost shows no repeated image description, and the PDFs appear as converted documents
  Fails when: the counts rise across two passes with no bucket change, an image is described again, or the PDFs are missing
