---
type: verdict
title: 'Verdict: move-driftwatch-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-driftwatch-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:45:02+00:00'
slug: move-driftwatch-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1 is resolved.

## Checked

- The existing justfile already has a `show` recipe printing `image : {{ _tag }}`; r2's grep catches an empty tag after the relative-path change.
- No cli test, prek hook or script names `services/driftwatch`.
- `build_rerank_goldset.py` output path fix is named.

## Findings

- p1: resolved.

## Notes

- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
