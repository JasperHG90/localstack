---
type: verdict
title: 'Verdict: lab-agents-apm-bundle reviewer round 1'
description: 'reviewer verdict for round 1 of lab-agents-apm-bundle: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:19:02+00:00'
slug: lab-agents-apm-bundle
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The package does what the plan says: one install puts the skill and its script where both harnesses look, and the script reaches the three agents by name. One README sentence became false. It needs a plain fix and no second look.

## Checked

- Gates: `gate_stamp` ran green, with pre_commit, cli_tests and r1 to r11 all exit 0 and none cached. `kmctl check` passes.
- Rows r1 to r11: read each test against its `fails_when`. Each asserts the failure it names. The fake `localstack` and `vault` answer only the exact call expected, and the fake gateway records path, headers and body.
- r12 (judgment), passes: SKILL.md names check, update, send, post, delete and schedule, and says to ask before sending and wait for a yes. The one exception is an action the operator asked for in exactly those terms, which is not acting first and telling later.
- r13 (judgment), passes: SKILL.md says `check` and `update` answer `Started.` at once, that the report comes on Telegram up to 45 minutes later, and not to wait or ask again. This matches `order` in `internal/orchestrator/request.go` and `CheckTimeout`.
- Install, in scratch folders: `--global --target claude,opencode` from the local path put both files in the Claude config folder and in `.config/opencode/skills/`, and printed `1 skill(s) integrated`. The same command with a GitHub package of the same shape (kmctl's `packages/kmctl/apm`) worked, as did `apm update --global --yes`.
- Lock: `apm install --frozen` on an exported copy of the staged tree succeeded, verified the deployed files against the lock and changed no tracked file.
- Script and skill against the server code: the maintainer and the diagnostician keep conversations by contextId, so `--context` works there. Their limit is 8 minutes, under the script's 590 seconds. `operator` is in every caller list.
- SKILL.md front matter parses as YAML. The description is 556 characters.
- Not checked: no live agent was called in this review (spike 2's output shows the three replies), opencode was not run, and the exact GitHub install command cannot run until the package is on main.

## Findings

- f1: `README.md` lines 170 and 171 say the skills, rules and subagents that `apm.yml` puts in `.claude/` are "each pinned to a commit". `./packages/lab-agents` has no ref, and the change itself exempts it in `test_apm_declares_the_tooling_pinned`. Say that `ask-agent` comes from `packages/lab-agents` in this repository and the rest are pinned.

## Notes

- A free-form message to the maintainer reaches a model that has tools to start a check or an update. Its instruction limits it to work the operator asks for, and the skill's ask-first rule covers any message that starts work, so this asks for no change.
