---
type: verdict
title: 'Verdict: move-hermes-to-applications plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of move-hermes-to-applications: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:38:53+00:00'
slug: move-hermes-to-applications
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fail on three findings, none invalidating. The stays list is right against the Terraform: `services.tf:285-298` reads `ov_auth_proxy.py`, `SOUL.md` and `skills/**/SKILL.md` and nothing else under `services/hermes/`. The Dockerfile's only `COPY` is `openviking_tools`, which moves with it, so the build context stays whole. `plugin.yaml` is inside `openviking_tools/` and moves with it; the `plugin.yaml` in `hermes.hcl:188` is a template destination, not a repo file.

## Checked

- `git grep services/hermes` outside .loop: the plan's list (hermes.md, the how-to, 0019, 0020, 0023) covers every hit to a moved file; the rest name `hermes.hcl` or staying files.
- `hermes.hcl:266` names `hermes/openviking_tools` in a jobspec comment; it stays stale by rule, and the outcome allows that.
- `cli/tests/test_justfile_env.py` checks only the two root justfiles; the new justfile's push recipe should still be a shebang recipe, as rebuild_hermes is.
- `kmctl check` does not fail on a missing `sources` path, so front matter is not a gate risk.

## Findings

- p1: cli tests read moved hermes files through Path segments; not in scope, not found by the grep, pytest gate fails.
- p2: eval r2 does not run the justfile's tag lookup; `--list` and `test -f` pass a broken relative path.
- p3: register-cron.sh has no stated fate, and `just rebuild_hermes` references go stale without matching the grep.
