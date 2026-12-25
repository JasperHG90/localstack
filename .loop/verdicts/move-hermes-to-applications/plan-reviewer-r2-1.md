---
type: verdict
title: 'Verdict: move-hermes-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-hermes-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:45:05+00:00'
slug: move-hermes-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1, p2 and p3 are resolved.

## Checked

- The Dockerfile's only COPY is `openviking_tools`, which moves; nothing that stays is in the build context.
- cli/tests hits for the hermes folder are exactly the three named tests; test_hermes_version.py:16/45 (Dockerfile, openviking_tools) move, :121/:153 (skills, SOUL.md) stay.

## Findings

- p1: resolved.
- p2: resolved.
- p3: resolved.

## Notes

- Embark's justfile comment naming `rebuild_hermes` is edited here while move-embark-to-applications moves that file. Git's rename detection normally merges this; if not, the conflict is one comment line.
- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
