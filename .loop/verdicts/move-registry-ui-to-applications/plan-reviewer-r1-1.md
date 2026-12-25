---
type: verdict
title: 'Verdict: move-registry-ui-to-applications plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of move-registry-ui-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:38:07+00:00'
slug: move-registry-ui-to-applications
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Pass. No open risk could break the plan.

## Checked

- Stays list: `services.tf` reads only `services/registry-ui.hcl` (line 857). No `file()`/`templatefile()`/`fileset()` reads anything under `services/registry-ui/`, so 'nothing stays' is correct, and only `backend/` and `frontend/` are tracked there.
- `backend/tests/test_main.py:105` reads `parents[2] / "frontend" / "index.html"`. Both folders move together, so the path still resolves.
- The Dockerfiles build from their own folders. Nothing depends on a file that stays.
- References: `git grep` finds the old path in `.okf/components/registry-ui.md`, the three docs the plan lists, and `deployments/applications/justfile` (lines 76 and 87). All are covered.
- No prek hook, CI workflow, `cli/tests` or `scripts/` path names `services/registry-ui`.
- 2.0 facts match the prose.

## Findings

None.

## Notes

- `deployments/applications/justfile` is edited by this ticket, move-dash-to-applications and move-hermes-to-applications. The dash recipes (lines 51-65 and 90-100) sit on both sides of the registry-ui recipes (67-88), with hermes just above, so branches built in parallel will hit textual merge conflicts there. Each one only deletes whole recipes, so fixing the conflict is mechanical, and each plan lists the file in `touches`, so the overlap is on record. Not a finding.
- The eval's `test ! -e` checks on the old path hold in a fresh worktree, but `git mv` leaves ignored `.venv/`, `__pycache__/` and tool caches behind in any checkout that has run the tests (the primary checkout has them today), so the old folder survives there until someone deletes it. Delete the leftover ignored folders after the move, or run the eval only in the ticket's worktree. This matters most here, because r1 checks that the whole `services/registry-ui` folder is gone.
- move-dash-to-applications says it writes the epic's layout decision record and README row 'first', but no ticket depends on it. That finding is filed against dash.
