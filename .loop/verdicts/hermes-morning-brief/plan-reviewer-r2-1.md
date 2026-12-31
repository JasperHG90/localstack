---
type: verdict
title: 'Verdict: hermes-morning-brief plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-morning-brief: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:11:36+00:00'
slug: hermes-morning-brief
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision settles p1, p2 and p4. The design for the brief itself is sound. Two things are left: the limit on
size is measured in the wrong place (p3), and the new outcome O3 can hide failures (p5). Both are small
changes to the plan.

## Checked

- The revised plan and its facts, against the findings of round 1.
- Hermes 1.1.2 on the Mac, read only. The `pre_tool_call` hook does get `api_request_id`
  (`hermes_cli/plugins.py`), and the id is new for each model call (`agent/conversation_loop.py`). So a limit
  per round can be built. `create_job` takes `enabled_toolsets` and `failure_deliver`, so a script of ours can
  make the job.
- How an MCP answer is wrapped: `tools/mcp/handlers.py` puts the text in `json.dumps({"result": ...})`, and
  `_maybe_wrap_untrusted` adds a few hundred characters. I computed the growth on invented rows.
- How a failure is routed: `_delivery_lane_value` in `cron/scheduler_delivery.py`,
  `cron/scheduler_turn_verdict.py`, and the standard text in `cron/scheduler_prompt.py`.
- The prompts and skills of the enabled jobs, only for whether they name `[CRON_FAILURE]`. None does.

## Findings

**p1: resolved.** The operator asks in the chat, and Hermes reads the mail as a tool result. ADR 0081 already
accepts that.

**p2: resolved.** No `context_from`, and the plugin refuses a Mac job that has one.

**p3: open, the way is right and the number is wrong.** Computed for an answer of 100 rows cut at 30,000:

| Text in the rows | After Hermes's JSON | Six of them |
|---|---|---|
| plain words | 31,246 | 187,476 |
| short lines | 33,211 | 199,266 |
| only quotes | 56,108 | 336,648 |

The wrapper text comes on top. A test of MacTools' own cut would pass while the limit in Hermes is broken.
Fix: cut on the length after the second `json.dumps`, or choose a cut that holds when every character
doubles, such as 15,000 with six calls. Let O1's check test a text of quotes and one of short lines
through that same wrapping. No spike is needed.

**p4: resolved.** O1 fixes P3, O2 fixes P1, O3 fixes P2 and O4 fixes P4. Decision record 0088 is new.

**p5: open, new with O3.**
- `failure_deliver` is read only when the run counts as failed. Hermes's standard text asks for
  `[CRON_FAILURE]` only when a delegated child failed, and no job's prompt or skill names the marker. So "still
  report a failure to Telegram" is true for a crash, and false for a job that could not write its result and
  says so in its answer. Fix: the script also adds to those three prompts that any failed step starts the
  answer with `[CRON_FAILURE]`, and the check has one run that fails that way.
- The operator asked to put the Mac into the brief. In round 1 the other reports became lines in it. Now they
  disappear when they succeed, and two of them no longer go into the chat, where the operator can
  ask about them today. Cite the operator's yes, or leave O3 out.
- O3 does not wait for the brief: it changes other jobs' records and has a visible effect of its own. That is a
  `behaviour` with `needs: none`. The shared script is no dependency.

## Notes

- O2's config change, link previews off, and the plugin should be live before the script creates the job.
