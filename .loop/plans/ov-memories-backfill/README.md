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
path's session sender: memory_policy self enabled, peer disabled,
`memory_types: ["entities"]`, working memory disabled, one message per file
with the whole text and its `viking://user/jasper/resources/projects/<repo>/...`
URI, and the same link-keeping line. One session per top-level `.okf/` folder,
generated `index.md` files left out. A folder too large for one session
(components, 465 KB) is split into sessions estimated under the 150k-token
`pending_token_threshold` with headroom, from the measured ratio (70 KB of
whole files was about 37k tokens). Sessions run one after another.

Before the first send it copies the user's memory tree through OpenViking's
API to a local folder given on the command line, and refuses to send if that
copy fails. The delivery record keeps each sent chunk, so a rerun skips what
went. It reads and adds only: no resource and no memory is deleted.

The full `.okf/` is 126 files, about 1 MB, so the run is about 500k tokens in
15 to 20 extraction calls. Merging into existing entity cards rewords some of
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
- checked by: Go tests against the fake OpenViking: one session per folder, the large folder split under the cap with whole files, `index.md` left out, nothing sent when the backup fails, a rerun sends nothing already sent; then the live run for `JasperHG90/localstack/`
- seen by: operator

## Could invalidate this plan

- none
