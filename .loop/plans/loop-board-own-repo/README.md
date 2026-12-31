---
type: plan
title: 'Plan: loop-board-own-repo'
description: The loop board sync calls the reusable workflow in JasperHG90/loop-board, and this repository drops its own copy of the script and its tests.
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:27:35+00:00'
slug: loop-board-own-repo
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# loop-board-own-repo

Relayed from: none

## Intent

The operator asked on 2026-12-31 for the loop board workflow, with everything that sets
up the board, in a public repository of its own, to reuse it across repositories.
`JasperHG90/loop-board` now holds the script, its tests and a reusable workflow. This
ticket makes localstack its first caller and removes the copy here, so a fix is made once.

- The workflow here keeps its name, its hourly schedule and `workflow_dispatch`. Its one
  job calls the workflow `sync.yaml` of that repository with the board token. The
  default title there is `localstack loop`, so the same project and issues are used.
- The script and its tests are deleted here. A small test keeps what this repository
  still decides: the triggers, the permissions and the single secret.
- The how-to and the reference page keep what a localstack reader needs and link to the
  new repository for the rest. A decision record says why the sync has its own repository.
- The new repository already fixes what the stubs `loop-board-sync-reviewer-f3` and
  `loop-board-records-reviewer-f3` describe. They can be dropped once this lands.

## Problems

- P1: The board sync can be used by this repository only, and a second repository would need its own copy of the script.

## Goals

- G1: One copy of the board sync serves every repository, this one included.

## Outcomes

### O1: The hourly sync here runs the reusable workflow and updates the same board and issues
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `.github/workflows/loop-board-sync.yaml`, `scripts/loop_board_sync.py`, `cli/tests/test_loop_board_sync.py`
- checked by: a test of the caller's triggers, permissions and secret, and a dispatched run whose log ends with the count of tickets in sync
- seen by: operator

### O2: The docs and a decision record name the new repository as the owner of the sync
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/how-to/set-up-the-loop-board.md`, `docs/reference/github-actions.md`, `.okf/decisions/`
- checked by: kmctl check and the how-to skeleton test
- seen by: operator

## Could invalidate this plan

- A workflow called from another repository cannot check out its own script. GitHub's contexts reference documents `job.workflow_repository` and `job.workflow_sha` for exactly this, with an example: spike:loop-board-own-repo/1.
