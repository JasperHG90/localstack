---
type: verdict
title: 'Verdict: move-dash-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-dash-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:44:45+00:00'
slug: move-dash-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1 is resolved: O2 holds the layout record and README row, and the six sibling plans depend on this ticket.

## Checked

- Stays list unchanged and correct: only `tiles.json` and `dash.hcl` are read by Terraform. `cli/tests/test_s3_cutover.py` reads `services/dash/tiles.json`, which stays.
- `git grep services/dash/` hits outside `.loop` are all in the listed docs, `.okf` pages, the root justfile, and files that move (main.py docstring, test_cluster.py usage line). `.okf/proposals/openviking-dashboard.md` is now listed.
- The new `show` recipe can build the image name from `dash_backend_version`/`dash_frontend_version` (services.tf:837-838), as the current recipes do; r2's grep needs a non-empty tag after the colon, so an empty lookup fails it.

## Findings

- p1: resolved.

## Notes

- r2 greps with `-q`, so if `show` prints both images and only one tag is empty it still passes. Worth printing both and checking both while building; not plan-breaking.
- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
