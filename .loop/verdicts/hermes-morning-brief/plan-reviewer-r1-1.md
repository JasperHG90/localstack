---
type: verdict
title: 'Verdict: hermes-morning-brief plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-morning-brief: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:06:46+00:00'
slug: hermes-morning-brief
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The core holds: a job limited to `mac`, checked per call by the plugin, is proven by spikes 1 and 6, and
the newspaper route by spike 5. The plan fails on two risks it does not list (p1, p2), on a limit that
nothing enforces (p3), and on facts that differ from the prose (p4). All four can be fixed by revising.

## Checked

- Read all six spikes: outcome and output. R1, R2 and R3 are settled by their evidence. R4 is settled for
  `session_search` and `context_from`, and not for large results. Spike 6 says so itself.
- Read `mac_tools_guard.py` on main and in the worktree of hermes-sends-mail, that worktree's
  `config.yaml`, and `server.py` in the worktree of hermes-reads-aloud.
- Read ADR 0077, 0081 and 0086.
- Read Hermes 1.1.2 on the Mac, without changing anything: `cron/scheduler_prompt.py`,
  `cron/scheduler_delivery.py`, `tools/results.py`, `agent/tool_executor.py`,
  `hermes_cli/cli_cron_lines.py`.
- Counted in the live store whether scheduled jobs use `session_search`: 37 results in 14 sessions, the
  last on 2026-11-19. No enabled job's prompt names it. So refusing it should not break a job of today.

## Findings

**p1: the brief enters the chat as the operator.** `_maybe_mirror_cron_delivery` in
`cron/scheduler_delivery.py` calls `mirror_to_session(..., role="user")`, with the prefix
`[Cron delivery: ...]`. ADR 0077 keeps model-written reports out of the chat for this reason: "no log line
speaks to Hermes as the operator". The comments in `config.yaml` repeat it for two routes. ADR 0081 accepts
that a mail can steer the model when Hermes reads it as a tool result in a chat. It does not accept that
text from a mail arrives as a user message every morning. The plan's own rule is that a mail never reaches
a job with a terminal, and this chat has one.
Ways out: leave `attach_to_session` off, and let the operator reply to or quote the item. Or let the plugin
hand the brief over as a tool result when asked. Or have the operator accept this risk by name, in the
plan and in the decision record.

**p2: old answers look like today's.** `_inject_context_from` walks the saved answers from new to old, skips
silent and blank ones, and injects the first it finds. The text around it says "most recent output" and
gives no date. The daily reflection may answer `[SILENT]`, so its line would then come from an earlier day.
The same happens to the headline when the paper did not run or is late. On Sundays and weekdays a
different newspaper job is the current one, and the other's old answer is still there.
The plan needs a rule that makes age visible, such as a date in each source job's answer that the brief
compares with today, and a start time after the last source job.
A spike can answer: what does the brief's prompt hold when a source job was silent, failed, or did not run
today?

**p3: nothing keeps the results small.** `messages_read` and `whatsapp_read` return up to 100 messages, each
cut at 20,000 characters, so one result can pass 50,000. A `pre_tool_call` hook cannot shorten a result.
`enforce_turn_budget` adds up every result of one turn, so "five together" is the wrong limit: a model
can ask for more in one turn. O1 names neither the mechanism nor `server.py`, and its check does not name
it. Hermes has a hook `transform_tool_result` that may do it in the plugin.
A spike can answer: does a limit in `transform_tool_result` apply before Hermes writes a large result to the
sandbox, and can the plugin keep a whole turn under 200,000 characters?

**p4: the facts differ from the prose.**
- P1 is "the brief does not know the operator's day". After O1 alone that is still true. O2 fixes P1 and
  P2. O1 serves G2, and the problem it does fix is not listed: a job with a terminal can already find in
  `session_search` what Hermes read on the Mac.
- O1's change does not say that every scheduled job loses `session_search`, or that `context_from` is
  refused on a job that reads the Mac. The prose does.
- O2 touches `register-cron.sh`, which sends `/cron add`. That command takes only name, deliver, skill,
  repeat, prompt and schedule, so it cannot make this job. The newspaper jobs are not in that script
  either. Say how the job is made and how the live jobs are changed.
- ADR 0081 says Hermes MUST refuse the tools to every session but the operator's Telegram chat, and lists
  this case under "Revisit when". That needs a new record beside the dated line, as ADR 0087 did.

## Notes

- agentgateway's traces hold every prompt, so the brief's mail text goes there too, and the trace analyst
  reads them. ADR 0086 covers that program, and its report goes to the operator's Telegram.
- One ticket is the right size. The risks are all about the same job and plugin.
