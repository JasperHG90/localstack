---
type: verdict
title: 'Verdict: move-driftwatch-to-applications plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of move-driftwatch-to-applications: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:38:11+00:00'
slug: move-driftwatch-to-applications
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fail on one premise finding: `services.tf` (a comment that names the moved README and justfile) and the shipped-goldset paths in `tests/test_goldset.py` are missing from the plan. Both are small, but `touches` should list `services.tf` for plan.split.

## Checked

- Stays list: `services.tf` reads `services/driftwatch/goldset.jsonl` (line 749) and `rerank-goldset.jsonl` (line 760) through `file()`, plus `services/driftwatch.hcl`. Nothing else. Correct.
- Dockerfile: `COPY . /build`, but only `.venv` and `src` reach the final image, and the goldsets are not baked in (the Dockerfile says so). Removing the jsonl files from the build context changes nothing. Its comment names `services/driftwatch/goldset.jsonl`, which stays, so it is still correct.
- justfile: `dotenv-filename` (`../../../../.devcontainer/.env`) and `_tag` (`../../services.tf`) are relative and must become `../../.devcontainer/.env` and `../../deployments/applications/services.tf`. The plan names both. `build_rerank_goldset.py` defaults its output to `Path(__file__).parent / "rerank-goldset.jsonl"`, which the plan also names.
- `driftwatch.hcl:127,145` name the goldset files, which stay. These are jobspec text and are not edited anyway.
- References: the listed docs and `.okf/components/driftwatch.md` cover the other hits. `docs/reference/retrieval-quality.md:129` names the moving README and is on the list.
- No prek hook, CI workflow, `cli/tests` or `scripts/` path names `services/driftwatch`.
- Eval commands are right and runnable. r1's pytest will catch (2) in the build.

## Findings

- p1: open. `services.tf` comment and `test_goldset.py` paths are missing from the plan and `touches`.

## Notes

- The eval's `test ! -e` checks on the old path hold in a fresh worktree, but `git mv` leaves ignored `.venv/`, `__pycache__/` and tool caches behind in any checkout that has run the tests (the primary checkout has them today), so the old folder survives there until someone deletes it. Delete the leftover ignored folders after the move, or run the eval only in the ticket's worktree. Here r1's `test ! -e .../driftwatch/src` is the check that would trip, because `src/driftwatch/__pycache__/` stays behind.
