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
  into `D/name`, so PDFs and everything else are delivered. An object that is
  empty or blank after trimming is skipped with an INFO line and no
  OpenViking call. A permanent refusal (a 4xx after the add) is recorded in a
  NATS key-value bucket by key and ETag; catch-up and the event path skip
  that version, and a new version is tried once.
- One send per version (O3). Catch-up checks again under the key lock that
  the key is still missing before it writes or uploads, so the event path
  and catch-up cannot both send it. After an add that errors or times out,
  the consumer lists `D/name`; files there mean OpenViking accepted it (the
  500-with-files case and a slow add), so the event is acked, not retried.
  The upload's client timeout rises to 10 minutes and the handler sends
  in-progress acks to JetStream while it waits, so a slow add is not
  redelivered to a second worker.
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
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`
- checked by: Go tests: a steady-state test that runs catch-up three times over text, a tiled image, a converted PDF, a zip tree, a dotted folder and a folder with no extension, and requires zero changing calls after the first pass; a ghost-folder test
- seen by: operator

### O2: Every non-text object is uploaded, blank ones are skipped, and a refused version is never sent again
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/internal/stream/stream.go`, `applications/ov-sync-consumer/main.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`
- checked by: Go tests for routing by type, blank skip, and a refused version skipped on the next pass and retried once when its ETag changes
- seen by: operator

### O3: One send per version, even across a slow add, a 500 that stored files, and a catch-up racing the event path
- kind: behaviour
- goal: G1
- fixes: P3
- needs: O1
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/main.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`
- checked by: Go tests: a client timeout during an add the fake completes, a 500 that stores files, and catch-up started while an event for the same new key is in flight each lead to exactly one add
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
- R2: Some type might be refused in a way that loops. Settled by spike:ov-sync-consumer-catchup-loop/4: of 22 types only blank files are refused with nothing stored (400, the same every time); a NUL-heavy binary returns 500 but stores files; the add's timeout field is ignored and the add finishes. Unknown types are covered by the refusal record, so none can loop.
