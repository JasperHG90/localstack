---
type: verdict
title: 'Verdict: hermes-morning-brief reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-morning-brief: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T12:15:41+00:00'
slug: hermes-morning-brief
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The guard's core holds: I found no way for a scheduled job with other tools to call the `mac` tools, and none for a job to take the brief's answer with `context_from`. Two gaps block. A job's answer can start a turn outside the cron run that has both a terminal and `session_search` (f1). And `computer_use`, which the plan counts as off, is on in this tree since the dependency was dropped (f2). Three doc fixes need no second look.

## Checked

- **Gates.** `gate_stamp` is green on fingerprint 09defd12: `pre_commit`, `cli_tests` and rows r1 to r10.
- **Rows r1 to r9.** I read each test. Each asserts its `fails_when`, including the control cases. r10 is a command, and it passes.
- **Row r11, by judgment.** Spike 7 records counts and states only. The run ended without an error. Calendar, reminders, mail, two chat apps and voice memos answered. There was one delivery to Telegram, no link, four mail lines, no empty part, and no answer written to a file. It meets the row. It ran on this code merged with two other tickets.
- **Hermes 1.1.2's source.** I read the hook dispatch, the unwrapping of `tool_call`, the old tool names, the cron tool's arguments, the check of `context_from`, the resolving of delivery targets, the frozen policy, and how children and workers copy the context.
  - The hook runs again under the real name for each bridged call, so an escaped or nested spelling does not get through.
  - Delegated children copy the cron mark.
  - `execute_code` offers no `session_search`.
  - The cron tool does not forward `model` or `base_url` from a model.
  - Hermes refuses a `context_from` id of a job that is gone.
- **The probe.** I ran it both ways. Every line is as wanted but the known seven-rounds one.
- **A probe of my own for f1**, with Hermes's code and without answering consent cards.
- **The live merged plugin.** It differs only by the mail-sending code, so f1 applies to it too. The job script is the same. Its `config.yaml` turns `computer_use` off.
- **Private data.** I found none in the staged diff or spike 7.

## Findings

**f1** (bug, blocking). `guard` refuses `session_search` only when `HERMES_CRON_SESSION` is set. A job with `deliver: bot-chat` hands its answer to `_deliver_to_bot_chat`, which admits it as a real turn in the Bot Chat. The gateway binds that turn with `cron_session=""`.

What I ran:
- In Hermes's code, an `email` and an `a2a` session each created a job with `deliver: bot-chat`. It was saved without a question.
- With this tree's `config.yaml`, the Bot Chat's surface (`gui`) resolves to toolsets with both `terminal` and `session_search`.
- `session_search` from a `local` and a `desktop` session passed the guard and returned earlier sessions.

I did not run the delivery itself end to end. That step is from the code, and `.okf/components/hermes.md` already records that such a turn had a shell.

So text from the web, or a task from another agent, can still lead a model with a terminal to what Hermes read on the Mac, now including the brief's own session. That is what goal G2 and the module's docstring rule out. The simplest fix is to refuse `session_search` unless the session is the operator's Telegram chat, as the guard does for `mac`. The dashboard's chat then loses it too. Add a case for a session that is neither cron nor Telegram.

**f2** (missing, blocking). The plan's "No model reaches them, because `computer_use` is off for all of Hermes" is false here: `disabled_toolsets` is `["browser", "a2a"]`. The entry is only in the merged live tree, from `hermes-sends-mail`. Deployed from main, this ticket would turn `computer_use` back on. A job may name it as a toolset, and it clicks in every app of the Mac, Mail included, without the guard. Whether its driver is installed on the Mac was not checked. The live tree's own comment says Hermes would install it by itself. Add `computer_use` to the list in this ticket, with a test.

**f3** (docs). `generated` is 11:37:08 and `verified` by the operator is 11:37:09. The eight records before it have 14 seconds to hours between the two. "Just set it up" is not an acceptance of this record. Ask the operator, or put it back to draft.

**f4** (docs). Say that the plugin closes `session_search`, and name the rest under the accepted risks: large rounds in the operator's own chat still go to the sandbox. Spike 4 measured that.

**f5** (docs). Change "such as a cron job" so that it allows for the exception in ADR 0088.

## Notes

- `FIXED` leaves out `model`, `provider` and `base_url`. Only the dashboard, the API and the command line can set them, which is the gap the plan accepts.
- The round limit counts only `mac` calls. Results of `tool_search` and `tool_describe` count toward Hermes's 200,000 too, but they would need about 20,000 characters to matter.
