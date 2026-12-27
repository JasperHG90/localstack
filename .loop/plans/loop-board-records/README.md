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
judgements, reflection, and the archive its files were packed in. The judgements
include the one that routed the ask to the loop, which loopctl keeps outside the
ticket's folder. Every ticket
on the ledger gets an issue and a card, old done and dropped ones included. It
worked when a sync of the ledger ends with one issue and one card for each
ticket, closed for done and dropped ones, and each issue lists that record.

ADR 0073 covers only open tickets and lets an issue hold only a description and a
link. `new:.okf/decisions/0074-every-loop-ticket-gets-an-issue-that-lists-its-records.md`
replaces that part, and the operator accepts it before the merge. The rest of
ADR 0073 holds: the sync never writes to loop-state, changes only issues its own
bot opened, keeps the token to the project scope, and never runs on a pull
request. An issue still never holds the plan's text. It also never holds an
account that signed or granted a step, because those hold the operator's email.

About 150 issues are missing. One job cannot write them all in its 15 minutes,
so a run opens at most 50 issues for closed tickets and the next run goes on.

With every done ticket on the board the operator will archive cards. The sync
must see archived cards and leave them alone. Otherwise it adds and writes them
again every hour. This covers `loop-board-sync-reviewer-f2`.

The operator asked for both outcomes in one request, and both change the same
function and the same decision, so they ship together.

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
- touches: `scripts/loop_board_sync.py`, `.github/workflows/loop-board-sync.yaml`, `docs/reference/github-actions.md`, `new:.okf/decisions/0074-every-loop-ticket-gets-an-issue-that-lists-its-records.md`
- checked by: tests that sync a ledger holding each kind of record, loose and packed
- seen by: operator

### O2: Every ticket has an issue and a card
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `scripts/loop_board_sync.py`, `new:.okf/decisions/0074-every-loop-ticket-gets-an-issue-that-lists-its-records.md`, `docs/reference/github-actions.md`, `docs/how-to/set-up-the-loop-board.md`
- checked by: tests that sync more closed tickets than one run opens, and a board with an archived card
- seen by: operator

## Could invalidate this plan

- The real ledger's old and packed tickets may lack records the issue needs, make
  a body GitHub refuses as too long, or put the operator's email in it. Settled
  by spike:loop-board-records/1.
