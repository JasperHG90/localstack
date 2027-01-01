---
type: verdict
title: 'Verdict: hermes-guard-automatic-turns plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-guard-automatic-turns: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:33:10+00:00'
slug: hermes-guard-automatic-turns
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revised plan closes the one gap from round 1, and I found no other risk that would break it.

## Checked

I read the revised plan and its facts, and the source of Hermes 1.1.2 for the new refusal. I ran nothing.

- **The hook sees the call**: `delegate_task` has its own way of running in Hermes, but `tool_executor.py` and `invoke_tool` both run the `pre_tool_call` hooks before it. So the guard can refuse it.
- **The model has one way to steer a child**: `delegate_task` with the action `steer`. The other callers of `steer_subagent` are the dashboard, the command line and plugins' own code.
- **The other actions are safe**: `continue` runs in the automatic turn's own context, so the Mac's tools are refused there. `list` and `stop` send the child no text.
- **Scheduled jobs and other chats**: the refusal is limited to Telegram turns, so they keep their own delegated work.
- **Goal**: G1 now matches ADR 0090 and what `job_change` lets through.
- **Facts**: the problem, goal and outcomes match the prose, and O1's checks name the steer.

The round 1 checks of the two marks, the resumed child and the morning brief still stand, because that part of the plan did not change.

## Findings

**p1**: resolved. The plan refuses the steer directly and inside `tool_call`, and O1 has a test for it.

## Notes

For the builder: Hermes reads the action as `(action or "").strip().lower()` (`agent/subagents/spawn.py:706`), so `" Steer "` also works. Compare it the same way. Inside `tool_call` the arguments come in several shapes, and refusing any that name both `delegate_task` and `steer`, in any case, is enough. That can also refuse a new child whose task text has the word "steer", which only costs an automatic turn a retry.
