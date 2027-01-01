---
type: plan
title: 'Plan: hermes-uses-office'
description: "Hermes opens, reads and edits the operator's Word, Excel and PowerPoint files in the real apps on the Mac, and saves them as PDF."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T12:36:48+00:00'
slug: hermes-uses-office
epic: hermes-macbook
depends_on: [hermes-sends-mail]
priority: null
schema_version: '2.0'
---

# hermes-uses-office

Relayed from: none

## Intent

Hermes makes Word, Excel and PowerPoint files with libraries in its sandbox. It cannot use the real apps on the Mac:
not see what the operator has open, not change it, and not show a file it made. The operator asked for
this integration on 2026-12-31.

MacTools gets tools for the three apps. Hermes can put a file from its sandbox in `Documents/Hermes` and open it, read
the open document with changes that are not saved yet, change it in place, and save a PDF that the real app makes.

A change to an open document stays unsaved, so that the operator can undo it or close without saving. The tools never
save over a file, never delete one, and never run a macro. A name that is taken gets a number.

Work by screen control is not part of this.

## Problems

- P1: Hermes cannot use the operator's Word, Excel and PowerPoint, only make files that never reach the Mac.

## Goals

- G1: Hermes works with the operator in the document that is open on the Mac, without a way to lose their work.

## Outcomes

### O1: Hermes puts a file on the Mac, opens it, reads and changes the open document, and saves a PDF
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/mac-tools/server.py`, `applications/mac-tools/window.swift`
- checked by: tests with a stand-in for the apps, and one new document per app on the Mac
- seen by: operator

### O2: The pages say what Hermes can do in Office
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/let-hermes-use-your-mac-apps.md`, `.okf/components/hermes.md`
- checked by: review
- seen by: operator

## Could invalidate this plan

- R1: The apps could refuse changes, because Office has no licence on this Mac, or stop at a dialog on the screen
  when a script opens a file or saves a PDF.
- R2: A file from Hermes's sandbox could have no way to the Mac, because the sandbox is in a virtual machine with its own disk.
