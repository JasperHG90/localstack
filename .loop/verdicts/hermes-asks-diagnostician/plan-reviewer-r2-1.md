---
type: verdict
title: 'Verdict: hermes-asks-diagnostician plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-asks-diagnostician: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T06:02:53+00:00'
slug: hermes-asks-diagnostician
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The new design is sound and better than the first. A tool with one fixed address removes the main risk, and spike 2 shows the real image loads it. One claim is still false: upstream's `a2a` toolset is not off, because a cron job can switch it on. The fix is one entry in a config list the ticket already edits.

## Checked

Read, not run: the revised plan, eval, spike 2's scripts and output, the draft diff, hermes-agent v0.23.4 source and the diagnostician's reply code.

- Listed risk. Spike 2 ran the lab's image 0.23.4-3 offline with a plugin identical to the draft. The plugin loads, `ask_diagnostician` appears in the `tool_search` catalog on the tool list it tried, a question reaches the fixed path and both limits resolve to 600. The `False` in its platform lines means the tool is deferred behind `tool_search`, not missing.
- The path through the sidecar. Spike 1's fallback case shows the unchanged sidecar passes a POST on `/a2a/` with the token, so dropping the sidecar change is right. Neither spike covers the edge or TLS. Model calls already take that way.
- The answer. The draft reads the task's artifacts, then its status message, which fits a diagnosis and a failure. The diagnostician cuts the evidence for any caller but `operator` and `orchestrator`, so the plan's statement that Hermes gets only the cause and next step holds.
- Facts against prose. One outcome, one problem and the touches match the draft.

## Findings

**p1: resolved.** `ask_diagnostician` takes a question only, and its address is a constant.

**p2: resolved.** The plan no longer claims a separation. It says every platform can ask and calls that accepted. The operator should confirm that acceptance is theirs.

**p3: resolved.** Both `timeouts.tools` limits become 600, above the 480 seconds a diagnosis may run and the tool's own 570.

**p4: resolved.** No platform list changes, so the test and the variable description stay correct.

**p5: upstream's a2a tools are still reachable through cron.** `_resolve_cron_enabled_toolsets` uses a job's own `enabled_toolsets` before any platform list, and nothing compares it with what the session that made the job had. Telegram, email and a2a sessions all have `cronjob`. `_a2a_tools_available` returns true when `A2A_PORT` is set, which `hermes.hcl` does. So a session tricked by a web page can schedule a job that has `a2a_call`, the tool the plan rejects because it calls any address from Hermes's process. The hole exists today, but the plan rests on it being closed and the draft writes that into `.okf/components/hermes.md`. Spike 2 and the draft test look only at platform lists, so both pass while it is open. In round 1 `disabled_toolsets` was no option because Telegram needed the toolset. Now nothing does, and the scheduler applies that list over a job's own. It removes the five client tools and does not touch Hermes's inbound A2A server.
