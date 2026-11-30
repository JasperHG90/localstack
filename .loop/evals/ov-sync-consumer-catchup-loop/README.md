---
type: eval
title: 'Eval: ov-sync-consumer-catchup-loop'
description: 'Definition of done for ov-sync-consumer-catchup-loop: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:02:36+00:00'
slug: ov-sync-consumer-catchup-loop
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: f90099fc02b804540bccad6392af4c61353a8d46e0bb10e49196b6145673c281
  at: '2026-11-30T21:02:36+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: a catch-up pass over an unchanged bucket makes no OpenViking call that changes anything: after a first pass delivers text, a tiled image, a small image, a PDF, .html, .csv, .drawio and an empty file (the fake OpenViking producing the layouts spike 3 measured: converted Markdown, preview, grid and tiles), a second and third pass make zero writes, uploads and deletes
  Fails when: the second or third pass makes any content/write, temp_upload, add resource or delete call, or the first pass misses any non-empty file
- r2: every non-empty file content/write refuses (PDF, .html, .csv, .drawio, images, other binaries) is uploaded into its own folder D/name, text content/write accepts is written as before, and an empty object is skipped with no OpenViking call
  Fails when: a PDF, .html, .csv or .drawio is written with content/write or skipped, an accepted text type is uploaded, or an empty object reaches OpenViking
- r3: catch-up never deletes or rewrites anything inside an accepted D/name; when the key leaves the bucket it deletes D/name once, and a file-less ghost D/name counts as gone and is not deleted again
  Fails when: catch-up deletes a tile, preview or converted file under D/name while the key exists, deletes a ghost D/name a second time, or leaves a D/name with files after its key is gone
- r4: an upload the client gives up on is not sent again by catch-up once OpenViking has files under D/name, and the upload timeout is long enough for a tiled image
  Fails when: after a client timeout during an add that OpenViking completes, the next catch-up uploads the same key again, or the upload timeout is 150 s or less
- r5: repo hooks (including go vet and the full Go suite), the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r6 (judgment): after the new image is pushed and only the consumer is re-applied, catch-up runs once and then OpenViking's ContentWrite and AddResource counts stop rising on an unchanged bucket, Bifrost shows no repeated image descriptions, and the PDFs appear in OpenViking as converted documents
  Fails when: the counts keep rising across two catch-up passes with no bucket change, an image is described again, or the PDFs are missing
