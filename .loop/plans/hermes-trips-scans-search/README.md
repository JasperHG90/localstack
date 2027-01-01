---
type: plan
title: 'Plan: hermes-trips-scans-search'
description: "Hermes finds trips and parcels in the operator's mail, reads PDFs and scans, and searches inside files."
slug: hermes-trips-scans-search
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-shortcuts-memos-maps]
status: draft
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T01:36:39+00:00'
---

# hermes-trips-scans-search

Relayed from: none

## Intent

The operator agreed to these three on 2026-12-30, after Shortcuts, Voice Memos and Maps: trips and parcels
from mail, text from scans, and search inside files.

It waits for data. On 2026-12-31 the MacBook's Mail had 33 mails, from June to September, none with a word for
a trip or a parcel in its subject or sender. Documents was empty, and Desktop and Downloads held no documents.

Found so far:

- PDFKit and Vision work in a program without a window. An invented receipt came back whole from an image, in
  Dutch, in about four seconds. `files_read` reads no PDF today, not even one with text in it.
- Spotlight is off on the MacBook, at the operator's wish, so `mdfind` finds nothing. The search has to open
  the files itself.
- `mail_search` with `mail_read` may already be enough for parcels. Try that on real mail first.

## Problems

- P1: Hermes cannot read a PDF or a scan.

## Goals

- G1: Hermes answers from the operator's mail and documents.

## Outcomes

### O1: Hermes reads a PDF or a picture
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/main.swift`, `applications/mac-tools/server.py`
- checked by: a live call on an invented scan
- seen by: operator

## Could invalidate this plan

none
