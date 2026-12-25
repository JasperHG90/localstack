---
type: plan
title: 'Plan: ov-sync-consumer-catchup-loop'
description: Stop ov-sync-consumer resubmitting files OpenViking already accepted, deliver PDFs and every other non-text file through OpenViking's upload route, and pin a steady catch-up pass at zero calls.
tags:
- plan
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T20:25:27+00:00'
slug: ov-sync-consumer-catchup-loop
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# ov-sync-consumer-catchup-loop

Relayed from: none

## Intent

On 2026-11-30 the consumer's catch-up pass
(`applications/ov-sync-consumer/internal/consumer/catchup.go`) kept OpenViking
busy for hours (consumer logs pasted by the operator). Every 15 minutes it
deleted the tiles and converted files OpenViking had made under an uploaded
image's folder, re-uploaded images whose upload outlasted the 150 s client
timeout, retried `.html`, `.csv`, `.drawio` and blank files that
`content/write` refuses, and re-read the PDFs it skips as binary, because it
keeps no memory between passes.

What OpenViking does with an upload (spikes 1, 3 and 4 of this ticket): add
resource `{to: D/name}` always leaves files under the folder `D/name` when it
accepts: converted Markdown for pdf, html, csv, sh, docx, xlsx, pptx and
files without an extension, NAME.md for drawio, the image itself or a
preview, grid and `tiles/` for a large image, a png for svg, an unpacked tree
for zip. A blank file gets 400 and leaves nothing, every time. A NUL-heavy
binary such as `.DS_Store` gets 500 yet leaves files. A recursive delete
leaves a file-less ghost `D/name` listed for good. A client that hangs up
still gets a finished add, and the add's own `timeout` field is ignored.

Operator decisions (2026-11-30): OpenViking keeps cutting up and converting
what it gets; once it has accepted a file the consumer never resubmits it;
PDFs are delivered; the bug must not come back.

Change, in `applications/ov-sync-consumer/`:

- Ownership (O1). For a key routed to upload, the consumer owns the folder
  `D/name`, not its contents: the key is accepted when `D/name` holds a file
  at any depth, and a `D/name` with no files counts as gone. Catch-up never
  looks inside an accepted folder. Anything else under a mapped root is
  judged as today: a file with no wanted URI is deleted; a folder that is not
  a wanted upload folder, holds no wanted URI below it and has files is
  deleted once, recursively. A folder's name never decides anything, so
  `.okf/`, `docs/` and `v1.2/` are plain folders. Dotfiles (`.abstract.md`,
  `.overview.md`) are never touched.
- Routing (O2). Text that `content/write` accepts (`.md .txt .json .yaml
  .yml .toml .py .js .ts`) is written as now. Every other object is uploaded
  into `D/name`, streamed from SeaweedFS to OpenViking rather than held in
  memory, so PDFs and everything else are delivered and a large file cannot
  push the task past its 128 MB. An object that is empty or blank after
  trimming is skipped with an INFO line and no OpenViking call.
- Junk is filtered out (operator, 2026-11-30): OS files (`.DS_Store`,
  AppleDouble `._*`, `Thumbs.db`, `desktop.ini`) and build and tool
  artefacts (any path under `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`,
  `.ruff_cache/`, `node_modules/`, `.venv/` or `.git/`, and `*.pyc`, `*.pyo`)
  are never sent and count as not wanted, so a copy already in OpenViking is
  deleted once by catch-up. A `.DS_Store` would otherwise get a 500 from
  OpenViking and still leave files (spike:ov-sync-consumer-catchup-loop/4).
- Delivery record (O2, O3). A NATS key-value bucket holds, per bucket key,
  the ETag last handled, its outcome and, for a version still being tried,
  how many sends failed and when the next may happen. Outcomes: delivered;
  refused (a 4xx from OpenViking, final at once); pending (a temporary
  failure: a held folder lock, a connection error, a 5xx that stored
  nothing, an event that dead-lettered); failed (pending five times). A
  pending version is retried no sooner than 15 minutes, 1 hour, 6 hours and
  24 hours after its 1st to 4th failure, by whichever of the event path and
  catch-up reaches it first; after the 5th failure it is failed (operator,
  2026-12-01). Both paths record the outcome of their own sends and skip a
  key whose current ETag is delivered, refused, failed, or pending and not
  yet due, so no version is sent more than five times, an outage longer
  than the event path's eight minutes of retries loses nothing, and a new
  ETag starts afresh. On the first pass after this ships the record is
  empty: catch-up records a present key's bucket ETag as delivered without
  sending it, so nothing already in OpenViking is resubmitted.
- One send per version (O3). Every send happens under the key lock and
  first reads the delivery record, so whichever of catch-up and the event
  path takes the lock second finds the version recorded and skips it, in
  either order. After an add that errors or whose client times out, the
  consumer lists `D/name`; a file there with a modification time at or after
  the add started means OpenViking stored this version (the 500-with-files
  case and a slow add), so it is recorded as delivered and the event is
  acked. An older file does not count, so a failed update is retried rather
  than lost. The consumer and OpenViking both run on radxa, so they share a
  clock. The upload's client timeout rises to 10 minutes, and the handler
  sends in-progress acks to JetStream while it works or waits on the key
  lock, so a slow add is not redelivered to a second worker.
- Deletes on the event path (O4). When a key routed to upload leaves the
  bucket, the event deletes `D/name` recursively and treats a file-less
  `D/name` as already gone, instead of the non-recursive delete that OpenViking
  refuses with 412 and that dead-letters today.
- Records: a new decision record supersedes ADR 0030's layout rule; the
  component page `.okf/components/ov-sync-consumer.md` and
  `docs/reference/openviking.md` follow.

It worked when a catch-up pass over an unchanged bucket makes zero writes,
uploads and deletes, PDFs appear in OpenViking as converted documents, and
after the consumer is back OpenViking's ContentWrite and AddResource counts
stay flat across passes with no bucket change.

## Problems

- P1: Catch-up deletes the files OpenViking makes from an upload (tiles, previews, converted Markdown), because it treats them as files with no bucket key.
- P2: Catch-up retries files it can never deliver (types content/write refuses, blank files) and skips PDFs, every pass, because it routes only images to upload and remembers nothing.
- P3: The same version of a file can be sent to OpenViking more than once: catch-up and the event path race on a new key, and a slow upload is retried after the client times out or JetStream redelivers it.
- P4: Deleting an uploaded key from the bucket fails on the event path (OpenViking refuses a non-recursive delete of D/name with 412), retries 20 times and dead-letters.

## Goals

- G1: Every file reaches OpenViking once per version, in the form OpenViking makes of it, and a catch-up pass over an unchanged bucket costs nothing.

## Outcomes

### O1: Catch-up owns an upload's folder, not its contents, and judges presence by files at any depth
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`, `.pre-commit-config.yaml`, `justfile`, `new:scripts/go_named_tests.sh`
- checked by: Go tests: a steady-state test that runs catch-up three times over text, a tiled image, a converted PDF, a zip tree, a dotted folder and a folder with no extension, and requires zero changing calls after the first pass; a ghost-folder test
- seen by: operator

### O2: Every non-text object is uploaded, blank ones are skipped, and a refused version is never sent again
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/internal/stream/stream.go`, `applications/ov-sync-consumer/main.go`, `deployments/applications/services/ov-sync-consumer.hcl`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`
- checked by: Go tests for routing by type, blank skip, junk (OS files, caches, compiled Python) filtered and an existing copy removed once, a refused or dead-lettered version skipped on later passes and retried once on a new ETag, the first-pass seeding of the record, and an upload streamed without reading the object into memory
- seen by: operator

### O3: One send per version, even across a slow add, a 500 that stored files, and a catch-up racing the event path
- kind: behaviour
- goal: G1
- fixes: P3
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/main.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`
- checked by: Go tests: a client timeout during an add the fake completes, a 500 that stores files, catch-up and an event racing for the same new key in both orders, and a failed update over existing files each lead to exactly one add per version, with the update retried
- seen by: operator

### O4: Removing an uploaded key deletes its folder once on the event path
- kind: behaviour
- goal: G1
- fixes: P4
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`
- checked by: a Go test that a NoSuchKey event for an uploaded key deletes D/name recursively once, including a tiled image's folder, and acks
- seen by: operator

## Could invalidate this plan

- R1: The listing might not show that an upload was accepted. Settled by spike:ov-sync-consumer-catchup-loop/3: an accepted add always leaves files under D/name, a re-add replaces in place, a dropped client still gets a finished add, and a recursive delete leaves a file-less ghost.
- R2: Some type might be refused or fail in a way that loops. Settled by spike:ov-sync-consumer-catchup-loop/4 for 22 types (only blank files are refused with nothing stored; a NUL-heavy binary returns 500 but stores files; the add's timeout field is ignored). Types it did not try are covered by the delivery record: a refused or dead-lettered version is never sent again.
