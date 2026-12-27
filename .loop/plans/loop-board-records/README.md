---
type: plan
title: 'Plan: loop-board-records'
description: Every loop ticket, done and dropped ones included, gets an issue and a card that list its reviews, judgements, spikes and other records.
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T18:17:27+00:00'
slug: loop-board-records
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-records

Relayed from: none

## Intent

The operator: "Done tickets etc. should also list other artefacts (reviews,
judgements and so on)", and, asked which tickets, "No ALL tickets".

Each ticket's issue lists what the loop recorded about it: the pull request or
commit, why it was dropped, its plan, eval, reviews with their verdicts, spikes,
judgements, reflection, and the archive its files were packed in. Every ticket
on the ledger gets an issue and a card, old done and dropped ones included. It
worked when a sync of the ledger ends with one issue and one card for each
ticket, closed for done and dropped ones, and each issue lists that record.

The sync still reads only the loop-state branch and writes one way (ADR 0073).
It prints no account that signed or granted a step, because those hold the
operator's email.

About 150 issues are missing. One job cannot write them all in its 15 minutes,
so a run opens at most 50 issues for closed tickets and the next run goes on.

With every done ticket on the board the operator will archive cards, so the sync
must also see archived ones. Otherwise it adds and rewrites them every hour.
This covers `loop-board-sync-reviewer-f2`.

## Problems

- P1: An issue links only the ticket's plan, so its reviews, judgements and spikes are hard to find.
- P2: Tickets that were done or dropped before the sync existed have no issue and no card.

## Goals

- G1: The operator reads a ticket's whole record from its issue.

## Outcomes

### O1: Each issue lists its ticket's record
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `scripts/loop_board_sync.py`, `.github/workflows/loop-board-sync.yaml`, `docs/reference/github-actions.md`
- checked by: tests that sync a ledger holding each kind of record, loose and packed
- seen by: operator

### O2: Every ticket has an issue and a card
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `scripts/loop_board_sync.py`, `docs/reference/github-actions.md`, `docs/how-to/set-up-the-loop-board.md`
- checked by: tests that sync more closed tickets than one run opens, and a board with an archived card
- seen by: operator

## Could invalidate this plan

- The real ledger's old and packed tickets may lack records the issue needs, make
  a body GitHub refuses as too long, or put the operator's email in it. Settled
  by spike:loop-board-records/1.
