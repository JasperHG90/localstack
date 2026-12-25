---
type: plan
title: 'Plan: ov-memories-backfill'
description: Send the current .okf state to OpenViking as entity-memory sessions once, after backing up the memory tree, so memories cover knowledge written before push sessions began.
slug: ov-memories-backfill
epic: null
depends_on:
- ov-memories-from-pushes
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:20:20+00:00'
---

# ov-memories-backfill

Relayed from: none

## Intent

`ov-memories-from-pushes` turns each push that changes `.okf/` files into one
OpenViking session, so memories follow changes from its deploy on. Knowledge
written before that never changes again in most files (accepted decision
records are kept as written), so it would never reach the memory tree. This
ticket sends the current `.okf/` state once.

A one-shot `ov-sync-consumer backfill <prefix>` subcommand, run with
`nomad alloc exec` in the consumer's allocation, reads the current `.okf/`
objects under one mapped prefix from the bucket and sends them with the push
path's session sender and its 70 KB chunking: memory_policy self enabled, peer disabled,
`memory_types: ["entities"]`, working memory disabled, one message per file
with the whole text and its `viking://user/jasper/resources/projects/<repo>/...`
URI, and the same link-keeping line. One session per top-level `.okf/` folder,
generated `index.md` files and non-Markdown files left out. A folder larger than 70 KB of whole
files is split into sessions of at most 70 KB, never splitting a file. 70 KB
(about 37k tokens) is the largest session measured to extract in one call
within inkling's 120 s timeout (`deployments/applications/services/openviking/ov.conf.json`);
the 150k-token `pending_token_threshold` is OpenViking's own split point, not
what the extraction model is known to handle. A single file over 70 KB goes
alone in its own session. That gives about 15 sessions for the 1 MB `.okf/`.
Sessions run one after another.

Before the first send it copies the user's memory tree through OpenViking's
API to a local folder given on the command line, and refuses to send if that
copy fails. The delivery record keeps each chunk's session id before its
messages go and marks it sent after the commit, so a rerun skips what went and
a crash between create and commit reuses the session. Chunk entries are keyed
with a leading NUL byte, as `carryOverMark` in
`applications/ov-sync-consumer/internal/consumer/record.go` is, because the
running consumer's catch-up `prune` in
`applications/ov-sync-consumer/internal/consumer/catchup.go` deletes every
entry under a mapped prefix that has no bucket object. The backup folder is
under the allocation's `/alloc` folder so `nomad alloc fs` can fetch it (the
image has no shell); restoring from it is manual. It reads and adds only: no resource and no memory is deleted.

The full `.okf/` is 126 files, about 1 MB, so the run is about 500k tokens in
about 15 sessions. Merging into existing entity cards rewords some of
them, which is accepted.

The outcome that shows it worked: after one run for `JasperHG90/localstack/`,
the memory backup folder holds the tree as it was, OpenViking holds one
committed session per chunk, entity memories linked to `.okf/` URIs exist for
every folder, and a second run sends nothing.

## Problems

- P1: The memory tree holds nothing from the `.okf/` knowledge written before push sessions began, and most of those files never change again

## Goals

- G1: The memories cover the current `.okf/` state once, with a way back if the merge goes wrong

## Outcomes

### O1: A one-shot backfill sends the current `.okf/` state as sessions after backing up the memory tree
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/ov-sync-consumer/main.go`, `new:applications/ov-sync-consumer/internal/consumer/backfill.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/README.md`, `.okf/components/ov-sync-consumer.md`, `ov-sync-consumer backfill`
- checked by: Go tests against the fake OpenViking: one session per folder, a large folder split into sessions of at most 70 KB with whole files, `index.md` left out, nothing sent when the backup fails, a rerun after a catch-up pass sends nothing already sent; then the live run for `JasperHG90/localstack/`
- seen by: operator

## Could invalidate this plan

- none
