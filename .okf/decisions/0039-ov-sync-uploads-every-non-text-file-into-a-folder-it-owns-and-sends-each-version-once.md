---
type: decision
title: "ADR 0039: ov-sync uploads every non-text file into a folder it owns and sends each version once"
description: "Every object content/write cannot take is added into D/name, which the consumer owns as a whole, and a NATS key-value record of each key version handled stops any version being sent twice."
tags: [decision]
generated:
  by: process:kmctl/0.18.0
  at: 2026-11-30T21:49:16Z
status: stable
sources:
  - resource: "applications/ov-sync-consumer/internal/consumer/catchup.go"
  - resource: "applications/ov-sync-consumer/internal/consumer/consumer.go"
  - resource: "applications/ov-sync-consumer/internal/consumer/mapping.go"
  - resource: "applications/ov-sync-consumer/internal/consumer/record.go"
  - resource: "applications/ov-sync-consumer/internal/consumer/openviking.go"
---

# ADR 0039: ov-sync uploads every non-text file into a folder it owns and sends each version once

## Context

On 2026-11-30 the consumer's catch-up pass kept OpenViking and its models
busy for hours. ADR 0030 placed an image at `D/name/name` and judged every
file under a mapped folder by whether a bucket key pointed at it. So each
pass deleted the tiles, previews and converted Markdown OpenViking makes
from an upload, re-sent images whose add outlasted the 150 s client timeout,
retried `.html`, `.csv`, `.drawio` and blank files that `content/write`
refuses, and re-read the PDFs it skipped. It kept no memory between passes.

Spikes on OpenViking v0.5.6-2 showed what an add with `to: D/name` leaves:
always files under `D/name` when it accepts, converted Markdown for most
types, previews and `tiles/` for a large image, an unpacked tree for a zip
(spike:ov-sync-consumer-catchup-loop/1, /4). A blank file gets 400 and
leaves nothing, a NUL-heavy binary gets 500 yet leaves files, a recursive
delete leaves `D/name` listed for good with no files, and an add finishes
after the client hangs up (spike:ov-sync-consumer-catchup-loop/3, /4). The
operator decided that OpenViking keeps converting what it gets, that PDFs
are delivered, and that a file it accepted is never sent again.

## Decision

Text that `content/write` creates (`.md .txt .json .yaml .yml .toml .py .js
.ts`) is written as before. Every other object is uploaded into `D/name`,
streamed from SeaweedFS, and the consumer owns that folder as a whole: the
key is present when `D/name` holds a file at any depth, catch-up never looks
inside it, and a `D/name` with no files counts as gone. A folder's name
decides nothing. A blank object, OS files and tool caches are never sent.

A NATS key-value bucket, `OV_SYNC_DELIVERED`, holds per bucket key the ETag
last handled and its outcome: delivered, skipped, refused (a 4xx, final at
once), pending, or failed. Every send happens under the key lock after
reading it, so a version is sent once whichever of catch-up and the event
path gets there first. After an add that errors or times out, a file under
`D/name` modified at or after the add started counts as delivered.

Any other failed send is pending: a held folder lock, a connection error or
timeout with nothing stored, a 5xx that stored nothing, or an event that
dead-lettered. The entry counts the failures and holds a not-before time,
and both paths record the outcome of their own sends. A pending version may
be sent again no sooner than 15 minutes, 1 hour, 6 hours and 24 hours after
its 1st to 4th failure, by whichever of catch-up and the event path reaches
it first. The 5th failure makes it failed until its ETag changes, and a new
ETag starts afresh. The operator chose this rule on 2026-12-01, after
review found that recording a dead-lettered event as failed lost files
during any outage longer than the event path's eight minutes of retries,
and that catch-up resent its own failures on every pass. Rejected: giving
up only on a refusal and retrying every other failure each pass, which
resends a version that fails with nothing stored every 15 minutes forever.

Rejected: writing every file byte for byte at its exact URI with
`content/batch-write`, which spike 1 showed stores any type without a
wrapper folder. It would stop OpenViking converting PDFs and cutting up
large images, which the operator wants kept. Also rejected: no record,
checking only that the key is still missing under the lock. The plan review
showed that cannot tell an old version's files from a new one's, so a
failed update would be acked and lost, and catch-up winning the lock would
still let the event send again.

## Consequences

- PDFs, HTML, CSV, drawio, zips and files without an extension reach
  OpenViking as the documents it makes of them.
- A catch-up pass over an unchanged bucket sends nothing.
- A version OpenViking refused is not tried again until its bytes change.
  Any other failing version is sent at most five times over about 31 hours,
  then not again until its bytes change. An outage shorter than that loses
  nothing.
- A failed send now waits at least 15 minutes for its retry, where before
  the event path retried within seconds. A folder lock held for a minute
  therefore delays a file by 15.
- The first pass after this ships records every key OpenViking already
  holds as delivered without sending it, unless OpenViking's copy is older
  than the object.
- Deleting an upload's key removes `D/name` recursively once and leaves a
  ghost folder, as ADR 0030 found for images.
- An object emptied in the bucket keeps its last copy in OpenViking, since a
  blank object is never sent.
- The listing after a failed add and the first-pass seeding both rest on
  file `modTime` as spike:ov-sync-consumer-catchup-loop/5 measured it for
  pdf, small and tiled png, and csv: whole-second UTC, set by an add, and
  moved forward by an add of changed bytes. An add of identical bytes does
  not move it. That is harmless because the record settles a version before
  any re-add: a delivered version is never added again. An identical re-add
  happens only when the record lost track, such as a crash between the add
  and the record write. If that add then errors, the listing does not see
  it as stored and the version is retried as pending, at most five times.

Supersedes [ADR 0030](0030-ov-sync-stores-images-in-openviking-per-file-folders.md).
