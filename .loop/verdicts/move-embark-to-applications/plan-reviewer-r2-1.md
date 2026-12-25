---
type: verdict
title: 'Verdict: move-embark-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-embark-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:45:17+00:00'
slug: move-embark-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1 (round 1, recorded by the dispatcher; the primary checkout holds only a placeholder for r1) is resolved, and the round-1 additions (services.tf:407 comment, embark.md wording) are in.

## Checked

- Dockerfile.embark has no COPY, so leaving config.toml, models.json and pull.sh behind cannot break the build.
- Dockerfile.openviking:23 names `services/embark/Dockerfile.embark`. Whichever of embark and openviking lands second sees it in `git grep services/embark/`, so the 'if that ticket has landed' clause holds in either order.

## Findings

- p1: resolved.

## Notes

- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
