---
type: verdict
title: 'Verdict: lab-agents-apm-bundle plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of lab-agents-apm-bundle: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T09:50:06+00:00'
slug: lab-agents-apm-bundle
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break the plan. Both listed risks are settled by spikes whose output answers them, and two install paths the spikes left out also work. Problems, goals and outcomes match the prose.

## Checked

- Spike 1: the script and stdout show SKILL.md and the script land in `.claude/skills/` for claude and `.agents/skills/` for opencode. opencode itself was not run; its folder rests on opencode's docs.
- Spike 2: stdout shows the three agents answered the same body and `A2A-Version: 1.0` header with TASK_STATE_COMPLETED, a contextId and text.
- Install from a path inside the installing repository (the spike used `../pkg`): run in a scratch repository with `./packages/lab-agents` and apm-cli 0.39.3. It installed both files for claude.
- Install over git from a package folder in a larger repository, for opencode: run with kmctl's `packages/kmctl/apm`, the same shape. Its skills and their scripts landed in `.agents/skills/`. `JasperHG90/localstack` is public, so other repositories can fetch it.
- Callers: `operator` is in `hermes_a2a_callers` and in both lists of `cluster_maintainer_a2a_callers`, so no Terraform change is needed.
- `cli/tests/test_agent_tooling.py`: a local path has no ref, so `test_apm_declares_the_tooling_pinned` would fail as it stands. The plan lists that file in `touches`. `test_opencode_is_gone` stays true, because the root targets only claude.
- Facts: O1 is a behaviour that ships alone. O2 is support and needs O1. The touches cover what the prose says changes.

## Findings

None.

## Notes

For the builder, none of these a finding:

- After an edit to the package, `apm install --frozen` refuses until a plain `apm install` rewrites `apm.lock.yaml`. Commit the lock with each edit.
- The how-to's install command names a git ref, so it can only be tried for real once the package is pushed.
- `check` answers `Started.` at once and the report comes later on Telegram, so the skill should not tell the agent to wait for the report.
- `docs/how-to/ask-the-cluster-maintainer.md` could link the new how-to too.
