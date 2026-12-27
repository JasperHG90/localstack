---
type: plan
title: 'Plan: loop-board-sync'
description: A scheduled GitHub workflow mirrors the open loop tickets to issues and a Projects board, with their blockers and a Now, Next or Later column.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:54:39+00:00'
slug: loop-board-sync
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-sync

Relayed from: none

## Intent

The loop's tickets can only be read through loopctl or as raw JSON on the `loop-state`
branch. The operator asked on 2026-12-27 for a GitHub project board and a roadmap, run
from CI, and accepted that the issues are public and that the roadmap has no dates.

A workflow on `main` runs every hour and by hand. It checks out `loop-state`, which
already holds every ticket and plan, and runs one script that makes GitHub match it:

- Each open ticket gets one issue: the slug as title, the plan's one-sentence
  description and a link to the plan as body. The plan's text is not copied.
- An issue closes as completed when its ticket is done, and as not planned when it is
  dropped. Tickets that were closed before the first run get no issue.
- `depends_on` becomes GitHub's "blocked by" link between open tickets.
- The board holds Stage, Epic, Priority and Horizon. Horizon is Now for a ticket past
  stub, Later for a stub with an open blocker, and Next for any other stub. The roadmap
  is the board grouped by Horizon, because GitHub's timeline view needs dates and the
  loop has none.

The loop is the only source. The sync overwrites edits on GitHub and never writes to
`loop-state`. It touches only issues that its own bot account opened and that carry its
marker, since anyone can open an issue on a public repository.

`GITHUB_TOKEN` writes the issues. GitHub does not let it reach a project, so the board
uses a classic token with only the `project` scope, in the secret `LOOP_BOARD_TOKEN`.
The board is private: number 3, "localstack loop", made by the spike. The spike also put
issue #16 on it, which is not a loop ticket; the sync leaves it alone.
The workflow never runs on `pull_request`, so a fork's code cannot reach that token.

The board is as fresh as the last push of `loop-state`, which can trail the local ledger.

## Problems

- P1: Nobody can see the open tickets, their stage or what blocks them on GitHub.

## Goals

- G1: The operator reads the loop's current work and its order on one GitHub board.

## Outcomes

### O1: Every open ticket has one issue with its blockers, and the issue closes with the ticket
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `new:scripts/loop_board_sync.py`, `new:cli/tests/test_loop_board_sync.py`
- checked by: tests against a fake GitHub that run the sync twice and find no second write, and that leave a stranger's issue with a copied marker alone
- seen by: operator

### O2: An hourly workflow keeps a project board of those issues with Stage, Epic, Priority and Horizon
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:.github/workflows/loop-board-sync.yaml`, `new:scripts/loop_board_sync.py`, `new:docs/how-to/set-up-the-loop-board.md`
- checked by: a test of the workflow's triggers and permissions, and a live run whose board matches the ledger
- seen by: operator

## Could invalidate this plan

- A classic token with only the `project` scope cannot add this public repository's issues to a board the operator's account owns, so the split between the two tokens fails. Settled by spike:loop-board-sync/2: it can. spike:loop-board-sync/1 failed because it read the board once, right after the add. GitHub lists a new item only after a delay, so the sync uses the item id that the add returns.
