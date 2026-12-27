---
type: plan
title: 'Plan: loop-board-from-code'
description: The loop board sync builds the whole project from code, with its fields, a Kanban view by Stage and a Roadmap view by Horizon, and puts a changed view back.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T09:42:27+00:00'
slug: loop-board-from-code
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-from-code

Relayed from: none

## Intent

The board from loop-board-sync depends on clicks: the project was made by a spike, and
the operator had to set the columns by hand, which left one Horizon view and no kanban.
ADR 0073's how-to says GitHub's API cannot set the columns. That is wrong for its REST
API. The operator asked on 2026-12-27 for a reproducible procedure.

The sync builds everything it needs on each run:

- It finds the project by its title, among the open projects of the token's owner, and
  creates it when there is none. The workflow names the title, not a number.
- It creates the fields that are missing, as today.
- It keeps two board views: Kanban, with the Stage options as columns, and Roadmap, with
  the Horizon options as columns. GitHub cannot change the columns of a view, so a view
  with one of these names and other columns or another layout is created again, and then
  the old one is deleted. Views with other names are left alone.

The view call is `POST /users/LOGIN/projectsV2/NUMBER/views`. It wants the login name; the
numeric id its documentation names returns 404.

The procedure is then: store the token, run the workflow. The how-to loses its clicking
step and the prerequisite project, and says how to rebuild a lost board: run the workflow.

## Problems

- P1: The project and its views exist only because someone made them by hand, so a lost or changed board cannot be rebuilt.

## Goals

- G1: The token and one workflow run are enough to get the same board every time.

## Outcomes

### O1: A run creates a missing project, its fields, and the Kanban and Roadmap views, and puts a changed view back
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `scripts/loop_board_sync.py`, `.github/workflows/loop-board-sync.yaml`, `cli/tests/test_loop_board_sync.py`
- checked by: tests against a fake GitHub that start without a project, with a changed view and with a view of the operator's, and a live run after the merge
- seen by: operator

### O2: The how-to sets up or rebuilds the board with commands only
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/set-up-the-loop-board.md`, `docs/reference/github-actions.md`
- checked by: the how-to skeleton test and a reviewer reading the steps
- seen by: operator

## Could invalidate this plan

- A token with only the `project` scope cannot create board views with chosen columns on a project the operator's account owns. Settled by spike:loop-board-from-code/1: it can, on scratch projects that the spike made and deleted.
