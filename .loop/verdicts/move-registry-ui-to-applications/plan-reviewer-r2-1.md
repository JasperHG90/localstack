---
type: verdict
title: 'Verdict: move-registry-ui-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-registry-ui-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:44:58+00:00'
slug: move-registry-ui-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. Round 1 passed with no findings; the plan now also depends on move-dash-to-applications and adds a `show` recipe checked by r2.

## Checked

- Nothing under `services/registry-ui/` is read by Terraform (`registry_ui_*_version` at services.tf:859-860 feed tags only), so the whole folder can go.
- `backend/tests/test_main.py` reads `../frontend/index.html`; both move together.
- No cli test, prek hook or script names the folder.

## Findings

None.

## Notes

- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
