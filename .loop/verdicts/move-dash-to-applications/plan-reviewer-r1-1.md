---
type: verdict
title: 'Verdict: move-dash-to-applications plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of move-dash-to-applications: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:37:56+00:00'
slug: move-dash-to-applications
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fail on one premise finding: the layout decision record and README row are epic-wide work with no outcome and no ordering. Otherwise the move is sound.

## Checked

- Stays list: `services.tf` reads only `services/dash/tiles.json` (`file()`, line 827) and `services/dash.hcl`. Nothing else under `services/dash/` is read by Terraform. Correct.
- Build contexts: the backend Dockerfile builds from `backend/` alone and the frontend from `frontend/` alone. Neither copies `tiles.json`, which reaches the job through the jobspec. Nothing at runtime or build time depends on a file that stays.
- `backend/tests/test_tiles.py:200` reads `Path(__file__).resolve().parents[2] / "tiles.json"`. The plan names this fix, so after the move it points at `../../../deployments/applications/services/dash/tiles.json`.
- No prek hook, CI workflow, `cli/tests` or `scripts/` path names `services/dash`.
- References: the listed docs and `.okf` pages cover the hits from `git grep`, except `.okf/proposals/openviking-dashboard.md:113` ('Measured from deployments/applications/services/dash'). The plan's own grep outcome will catch that one. The `###` comment at `services.tf:822` names `tiles.json`, which stays, so it is still correct.
- Eval commands are right and runnable as written.

## Findings

- p1: open. The layout decision record and README row have no outcome and no ordering.

## Notes

- `deployments/applications/justfile` is edited by this ticket, move-registry-ui-to-applications and move-hermes-to-applications. The dash recipes (lines 51-65 and 90-100) sit on both sides of the registry-ui recipes (67-88), with hermes just above, so branches built in parallel will hit textual merge conflicts there. Each one only deletes whole recipes, so fixing the conflict is mechanical, and each plan lists the file in `touches`, so the overlap is on record. Not a finding.
- The eval's `test ! -e` checks on the old path hold in a fresh worktree, but `git mv` leaves ignored `.venv/`, `__pycache__/` and tool caches behind in any checkout that has run the tests (the primary checkout has them today), so the old folder survives there until someone deletes it. Delete the leftover ignored folders after the move, or run the eval only in the ticket's worktree.
