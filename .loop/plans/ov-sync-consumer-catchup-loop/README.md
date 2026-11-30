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
busy for hours (consumer logs pasted by the operator). Every 15 minutes it:

- deleted the tiles, previews and converted files OpenViking had made under an
  uploaded image's folder, because no bucket key matched them, which made
  OpenViking re-summarise every folder above;
- uploaded again images whose upload had outlasted the 150 s client timeout
  (`applications/ov-sync-consumer/main.go`), so the model described them again;
- tried `.html`, `.csv`, `.drawio` and empty files that `content/write`
  refuses, and re-read the PDFs it skips as binary, every pass, because it
  remembers nothing between passes.

spike:ov-sync-consumer-catchup-loop/1 showed what OpenViking does with an
uploaded file: a PDF, `.html` or `.csv` becomes D/name/STEM.md, `.drawio`
becomes D/name/NAME.md, an image over 4096 px or 10 MB becomes a preview,
a grid and `tiles/`, and only a small image keeps `D/name/name`. The operator
wants that processing (2026-11-30): OpenViking cuts up and converts what it
gets, and once it has accepted a file the consumer never resubmits it.

Change, in `applications/ov-sync-consumer/`:

- Routes by type: text `content/write` accepts (`.md .txt .json .yaml .yml
  .toml .py .js .ts`, from OpenViking's storage/content_write.py) is written as now; every
  other non-empty file goes through `temp_upload` and add resource into its
  own folder `D/name`, as images do (ADR 0030). PDFs are delivered.
- Ownership: for an uploaded key the consumer owns the folder `D/name`, not
  its contents. The key counts as accepted when `D/name` holds at least one
  file at any depth (spike:ov-sync-consumer-catchup-loop/3): a recursive delete
  leaves `D/name` listed for good, empty or holding only an empty `tiles/`, so
  "listed as a folder" is not enough. Catch-up never uploads an accepted key
  again and never deletes anything inside `D/name`. When the key leaves the
  bucket it deletes `D/name` recursively, and treats a `D/name` with no files
  as already gone, so a ghost is not deleted every pass. A changed file still
  reaches OpenViking once through its live event; a second add replaces the
  folder's files in place.
- Empty objects are skipped with no OpenViking call.
- The upload client gets a longer timeout, so a slow upload is not sent twice
  by the event path's retry.
- A new decision record supersedes ADR 0030's layout rule; the component page
  `.okf/components/ov-sync-consumer.md` and `docs/` pages that describe the
  layout follow.

It worked when a catch-up pass over an unchanged bucket makes zero uploads,
writes and deletes, PDFs appear in OpenViking as converted documents, and
Bifrost shows no repeated image descriptions after the consumer is back.

## Problems

- P1: Catch-up resubmits files OpenViking already accepted, deletes what OpenViking made from them, retries files it can never deliver, and never delivers PDFs, so it keeps OpenViking and the model busy on an unchanged bucket.

## Goals

- G1: Every file reaches OpenViking once per change, in the form OpenViking makes of it, and a catch-up pass over an unchanged bucket costs nothing.

## Outcomes

### O1: Catch-up leaves accepted files alone, uploads every non-text type once, and does nothing on an unchanged bucket
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/ov-sync-consumer/internal/consumer/catchup.go`, `applications/ov-sync-consumer/internal/consumer/consumer.go`, `applications/ov-sync-consumer/internal/consumer/mapping.go`, `applications/ov-sync-consumer/internal/consumer/openviking.go`, `applications/ov-sync-consumer/main.go`, `applications/ov-sync-consumer/internal/consumer/consumer_test.go`, `applications/ov-sync-consumer/internal/consumer/fakes_test.go`, `deployments/applications/services.tf`, `deployments/infrastructure/services.tf`, `.okf/components/ov-sync-consumer.md`, `.okf/decisions/`, `docs/reference/openviking.md`
- checked by: Go tests through the `ov-sync-consumer-go` hook, among them a steady-state test that runs catch-up twice over a bucket holding text, a tiled image, a PDF, `.html`, `.csv`, `.drawio` and an empty file, with the fake OpenViking producing the layouts spike 1 measured, and requires zero OpenViking calls that change anything on the second pass
- seen by: operator

## Could invalidate this plan

- R1: The consumer might not be able to tell from OpenViking's listing that an uploaded key was accepted. Settled by spike:ov-sync-consumer-catchup-loop/3: every accepted add leaves files under `D/name` (converted Markdown, tiles, or the image), an empty file creates nothing, a re-add replaces in place, a dropped client still gets a finished add, and a recursive delete leaves a file-less ghost; so "has a file at any depth" is the test, and a file-less `D/name` counts as gone.
