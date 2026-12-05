---
type: verdict
title: 'Verdict: move-mlflow-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-mlflow-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:45:09+00:00'
slug: move-mlflow-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1 and p2 are resolved.

## Checked

- Nothing under `services/mlflow/` is read by Terraform; both COPY sources move.
- `git grep services/mlflow/` outside `.loop` hits mlflow.md, 0038 (draft), services.tf:614, secrets.tf:399 and the jobspec comment (stays stale by rule). All covered.

## Findings

- p1: resolved.
- p2: resolved.

## Notes

- `storage.tf` is in `touches` but its only mention (line 61) names `services/mlflow.hcl`, which stays. A harmless extra.
- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
