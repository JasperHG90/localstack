---
type: eval
title: 'Eval: ov-sync-consumer-catchup-loop'
description: 'Definition of done for ov-sync-consumer-catchup-loop: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T21:24:04+00:00'
slug: ov-sync-consumer-catchup-loop
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 9e5dd6a00fdd50743132e14c1073394513c7bdae34246d6858d663da0929b381
  at: '2026-11-30T21:24:04+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: catch-up over an unchanged bucket makes no OpenViking call that changes anything: after a first pass delivers text, a tiled image, a small image, a PDF, a zip, .html, .csv, .drawio, a blank file, a dotted folder (.okf) and a folder without an extension holding text, a second and third pass make zero writes, uploads and deletes, and never delete a tile, preview or converted file inside an accepted D/name
  Fails when: the second or third pass makes any content/write, temp_upload, add resource or delete call, the first pass misses a non-blank file, or any file inside an accepted D/name is deleted
- r2: routing by type: text content/write accepts is written, every other non-blank object is uploaded into D/name with the body streamed, a blank object and junk (.DS_Store, ._*, Thumbs.db, desktop.ini, anything under __pycache__/, .pytest_cache/, .mypy_cache/, .ruff_cache/, node_modules/, .venv/ or .git/, and *.pyc, *.pyo) reach nothing and an existing junk copy in OpenViking is deleted once; the delivery record keeps the handled ETag and outcome per key, so a delivered, refused or dead-lettered version is not sent again, a new ETag is tried once, and the first pass after release records present keys without sending them
  Fails when: a PDF, .html, .csv, .drawio or other non-text object is written or skipped, an accepted text type is uploaded, a blank object or any junk path reaches OpenViking, a junk copy survives a pass, a recorded version is sent again, the first pass resubmits a present key, or an upload reads the whole object into memory
- r3: a ghost D/name with no files counts as gone, a folder whose name looks like a file is judged by its contents, and a folder with no wanted URI below it is deleted once
  Fails when: a ghost is deleted on more than one pass, a dotted or extensionless folder of wanted text is deleted, or a stale folder with files survives a pass
- r4: one add per version: a client timeout during an add the fake completes, a 500 that stores files, catch-up and an event racing for the same new key in either order each cause exactly one add and an ack; a failed update over the old version's files is retried, not acked; in-progress acks keep JetStream from redelivering a slow add or one waiting on the key lock
  Fails when: any of those cases makes a second add of a version, a failed update is acked as delivered, the event is retried or dead-lettered when OpenViking stored the version, or the upload client timeout is 150 s or less
- r5: a NoSuchKey event for an uploaded key deletes D/name recursively once, including a tiled image's folder, and acks
  Fails when: the event path issues a non-recursive delete on D/name, retries, dead-letters, or deletes a ghost again
- r6: repo hooks (go vet and the full Go suite included), the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r7 (judgment): after the new image is pushed and only the consumer is re-applied, catch-up runs, then OpenViking's ContentWrite and AddResource counts stay flat across two passes with no bucket change, Bifrost shows no repeated image description, and the PDFs appear as converted documents
  Fails when: the counts rise across two passes with no bucket change, an image is described again, or the PDFs are missing
