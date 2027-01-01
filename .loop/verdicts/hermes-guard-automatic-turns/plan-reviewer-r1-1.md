---
type: verdict
title: 'Verdict: hermes-guard-automatic-turns plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-guard-automatic-turns: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:31:38+00:00'
slug: hermes-guard-automatic-turns
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The rule itself holds: I found no start of an automatic turn in the operator's Telegram chat that reaches the hook with both marks off. One way around the rule is missing from the plan. An automatic turn can steer a child that a typed turn started, and that child still counts as the operator's. The fix is small, so the plan needs a revision and no rethink.

## Checked

By reading the plan, the guard, pull request 282's lines, the output of spike 2, and the source of Hermes 1.1.2. I ran nothing.

- **`resumed_private_turn`**: cannot give an event with both marks off in this chat. It returns None without an asker. The asker comes from `private_asker()`, which needs the adapter's `reply_is_private`. Only the Slack adapter has that, and nothing sets a True `_reply_private` for Telegram. With None there is no event, and the plan's rule refuses. Its only caller is the automatic resume of subagents, which is off by default (`delegation.auto_resume`), and our `config.yaml` does not set it.
- **Other events built without `internal`**: `/retry`, `/queue`, `/steer`, the leftover of a steer and the first round of a `/goal` all come from a typed message. Later `/goal` rounds on the old path set `inherit_channel_pin`. The mark survives storage and a restart: rows with `automation` get `internal` again, and `inherit_channel_pin` is stored.
- **Mixing**: an internal event never steers or interrupts a running turn (`run_inbound.py:842`). The busy queue merges only events with equal marks, the adapter drops an internal event for an occupied slot, and the durable queue does not batch an automatic row with a native message. So a leftover steer is always typed text.
- **Background work of a typed turn**: the review after a turn may call only memory, skill and file reading tools, plus tools named in its config. A process that ends starts a new, internal turn. A child keeps the typed event, which the plan accepts, except for p1. `continue` from an automatic turn starts the child in the automatic turn's context, so it is refused.
- **`job_change`**: with the new test, an automatic turn can no longer change, run or remove `morning-brief`. See Notes for what stays open.
- **Morning brief**: unchanged. `guard` takes the `cron` branch before the operator test, and `job_problem` does not read the turn's event.
- **Facts**: the problem, goal and outcomes match the prose, apart from the wording of G1 in Notes.

## Findings

**p1**: a typed message starts a background child. The child runs in a copy of the typed turn's context, and spike 2 shows its event with both marks off. While it runs, a `/loop` tick or the end of a process starts an automatic turn in the same chat. That turn calls `delegate_task` with `action: "steer"`, the child's id (from `action: "list"`) and any message.

`_handle_control_action` checks only that the child belongs to the same conversation. `steer_subagent` then calls `agent.steer(text)`, and the child reads the text as a user message. The child has the parent's toolsets, `mac` among them, so it reads what the text asks for, and its answer comes back to the chat as the next automatic turn. Text from outside then decides what Hermes reads in the operator's mail, which is what the ticket is meant to stop. `guard` returns early for `delegate_task`, because the name holds neither `mcp__mac__` nor `session_search`.

What would settle it: in a Telegram turn that is not the operator's, the guard also refuses `delegate_task` with `action` `steer`, directly and inside `tool_call`, with a test for both. Or the plan names this path and the operator accepts it. If the builder doubts the path, a spike can ask: does a steer from a `/loop` tick make a running child of a typed turn call the probe tool with both marks off?

## Notes

Not findings:

- An automatic turn can still create a new job that has only `mac`, as every session with `cronjob` can today. ADR 0090 allows that, because such a job only reads and answers only to the operator. G1 says "the morning brief's own job", which is narrower than what the guard allows; "a job that can do nothing else" would be exact.
- The resume of a main turn after a restart did not run in the spike. Its event is built with `internal=True` in the source, and a turn without an event is refused, so this leaves no open risk.
