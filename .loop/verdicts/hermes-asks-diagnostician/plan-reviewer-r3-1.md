---
type: verdict
title: 'Verdict: hermes-asks-diagnostician plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of hermes-asks-diagnostician: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T06:04:14+00:00'
slug: hermes-asks-diagnostician
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

No open risk could break this plan. It now turns upstream's `a2a` toolset off in `agent.disabled_toolsets`, which also covers cron jobs, and Hermes gets one tool with one fixed address.

## Checked

- Read the revised plan, the eval and the staged draft's config, knowledge page and tests.
- Read again against the v0.23.4 source from round 2: `_resolve_cron_disabled_toolsets` adds `agent.disabled_toolsets` to every cron run, and the disabled list is subtracted after a job's own toolsets are added.
- The coordinator reports a check in the real image with `A2A_PORT` set: `a2a_call` is offered with only `browser` off, and no a2a tool with both off, while `ask_diagnostician` stays. It fits the source. I did not run it, and no spike records it.
- Problems, goals and outcomes match the prose, and the touches cover the change.

## Findings

**p1: resolved.** The new tool takes a question only.

**p2: resolved.** The plan makes no claim of separation between platforms.

**p3: resolved.** Both tool limits are 600 seconds.

**p4: resolved.** No platform list changes.

**p5: resolved.** The config, row r2, the test and `hermes.md` all name the disabled list and why a platform list is not enough.

## Notes

The plan leaves it to the pull request to tell the operator that cron, email and other agents' tasks can ask too. The pull request must say so.
