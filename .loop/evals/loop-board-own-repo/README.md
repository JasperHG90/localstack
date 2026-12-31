---
type: eval
title: 'Eval: loop-board-own-repo'
description: 'Definition of done for loop-board-own-repo: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:33:10+00:00'
slug: loop-board-own-repo
signoff:
  signer: delegated:jasperginn@gmail.com/claude-code
  hash: 69331ee55338ab618d0af53fef2ef5585ccd086d3111e339a9fa481e70c1f30a
  at: '2026-12-31T11:33:10+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The loop-board-sync workflow here has one job, and that job calls the reusable workflow of JasperHG90/loop-board at a pinned commit, for the same board.
  Fails when: The new test test_caller_runs_the_pinned_reusable_workflow in cli/tests/test_loop_board_sync.py (the builder writes it) is missing or fails. It reads .github/workflows/loop-board-sync.yaml and must fail when there is not exactly one job, when the job's uses is not JasperHG90/loop-board/.github/workflows/sync.yaml@ followed by 40 lowercase hex characters, when the job has steps, when it passes a project input other than "localstack loop" (passing none is fine), or when a concurrency group of the workflow or the job is loop-board-called-sync.
- r2: The caller starts only hourly and by hand.
  Fails when: The new test test_caller_runs_hourly_and_by_hand_only in cli/tests/test_loop_board_sync.py (the builder writes it, replacing test_workflow_runs_hourly_and_by_hand_only) is missing or fails. It must fail when the triggers are not exactly schedule and workflow_dispatch, or when schedule is not one cron entry with a fixed minute from 0 to 59 followed by four asterisks.
- r3: The caller gives the called workflow only the permissions it needs and only the board token.
  Fails when: The new test test_caller_grants_two_permissions_and_one_secret in cli/tests/test_loop_board_sync.py (the builder writes it) is missing or fails. It must fail when the permissions that apply to the calling job are not exactly contents: read and issues: write, or when the job's secrets are not exactly the mapping LOOP_BOARD_TOKEN: ${{ secrets.LOOP_BOARD_TOKEN }} (secrets: inherit fails).
- r4: The pinned commit exists in the public repository and holds a workflow that can be called.
  Fails when: The caller file has no uses line for JasperHG90/loop-board/.github/workflows/sync.yaml with a 40-character commit, or GitHub does not serve that file at that commit without a login, or the served file has no workflow_call trigger.
- r5: This repository holds no copy of the sync script, and nothing live points at the old one.
  Fails when: scripts/loop_board_sync.py exists, or any file outside .loop/ and .okf/decisions/ holds the text scripts/loop_board_sync. Accepted decision records may keep naming it.
- r6: The how-to and the reference page both link to the new repository.
  Fails when: docs/how-to/set-up-the-loop-board.md or docs/reference/github-actions.md does not hold https://github.com/JasperHG90/loop-board.
- r7: A new decision record names the new repository as the home of the board sync.
  Fails when: No numbered record in .okf/decisions/ other than 0073 and 0074 holds JasperHG90/loop-board. A correction line in 0073 or 0074 does not count.
