---
type: verdict
title: 'Verdict: move-openviking-to-applications plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of move-openviking-to-applications: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:45:13+00:00'
slug: move-openviking-to-applications
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. p1 and p2 (round 1, recorded by the dispatcher; the primary checkout holds only a placeholder for r1) are resolved.

## Checked

- Terraform reads only `ov.conf.json` (services.tf:451); the prek hook's `files:` pattern matches only that and the jobspec, so it is unaffected.
- Dockerfile COPY is only `keep-paid-results.patch`, which moves.
- `git grep services/openviking/` hits to moved files are all covered, including scripts/check_openviking_config.py:208, services.tf:465/468 and 0021.

## Findings

- p1: resolved.
- p2: resolved.

## Notes

- `cli/tests/test_openviking_keep_paid_results.py:18` sets `CONFIG = IMAGE_DIR / "ov.conf.json"`. Repointing IMAGE_DIR alone breaks CONFIG, because ov.conf.json stays; it needs its own path to `deployments/`. r1's pytest catches it.
- `deployments/infrastructure/oidc.tf` is listed, but its only mention (line 618) names ov.conf.json, which stays. Nothing to change there.
- The eval's `test ! -e` checks on old paths hold in a fresh worktree; in a checkout that has run the tests, ignored `.venv/`, `__pycache__/` and caches survive `git mv`. Run the eval in the ticket's worktree or delete them.
