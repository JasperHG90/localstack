---
type: verdict
title: 'Verdict: hermes-asks-analyst reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-asks-analyst: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T08:16:12+00:00'
slug: hermes-asks-analyst
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The code is sound: I found no way past the guard and no fault in the plugin, jobspec or gateway route. It cannot pass yet, because three signed rows are not met. The tests for r4, r5 and r6 skip cases their rows name, and the decision record leaves out the main risk the operator must accept and misstates another. All fixes are small, in tests and text.

## Checked

- **Gates.** I ran `gate_stamp`: green, fingerprint 7edc9aa6, both gates and rows r1 to r8. The five changed test files also pass on their own (280 tests).
- **Guard, by reading it and a Hermes source tree.** That tree is 1.0.6, not the deployed 1.1.2, so this is supporting evidence only.
  - A hook that raises or times out blocks the call.
  - `tool_call` is unwrapped and the hook runs again for the real tool, so an odd spelling in the wrapper's arguments does not help.
  - `execute_code` can call seven fixed tools, and `ask_analyst` is not one.
  - A context with no turn event is refused. Desktop, API, CLI, A2A, webhook and cron turns fail the platform or cron check.
  - Work the operator's turn delegated may ask. That is the existing rule, and automatic turns cannot steer it.
- **Profiles ship and triage.** They enable and receive only the `github_triage` plugin, so they have no `ask_analyst`.
- **Plugin against the real server.** `server.go` takes the context id from the caller, keys conversations by caller and context id, and returns one artifact, or a failed status with a message. The plugin reads both. A run ends after 480 seconds, under the plugin's 570. The analyst sets no `Reply`, so the whole answer comes back.
- **Jobspec and gateway.** Templates, copy and remove lines, and the services.tf values agree. Route, tokens and callers file derive from the one variable.
- **Mutations, in a scratch copy.** With `SECONDS = 5`, `ask_analyst` gone from the rm line, and the guard allowing `ask_analyst` on platform `cron`, all 11 tests of r1 to r6 still passed. Removing the guard's check altogether does fail r6.
- **r1, r2, r3, r7, r8.** Each test asserts its row.
- **r9, by judgment.** Not met, see f3 and f4. ADR 0086's requirement is replaced, the gateway reference lists `hermes`, and the variable's description is right.
- **ADR 0089.** No requirement is broken. Experiments keep their limits in the analyst's code, and 0094 names the cost.

## Findings

- **f1** (blocking). The r6 test runs platforms local, desktop, webhook, a2a, cli and empty, and cron on telegram and empty. The row also names email, api_server, discord, platform `cron`, the running job `BRIEF`, and a list with `terminal` first. Hermes gives a scheduled run the platform `cron`, so the real case is the one missing. The guard does refuse it today. Nothing would catch a regression.
- **f2** (blocking). In r4 the failed-task case looks for `It broke` only, not `TASK_STATE_FAILED`. In r5 nothing reads the plugin's `SECONDS`, and nothing checks the rm line.
- **f3** (blocking). The risks in ADR 0094 cover steering, chat history and Hermes's wording. They do not say that Hermes's own token now opens the analyst, and that only the guard in Hermes, not the gateway, holds this to the operator's messages. Row r9 asks for exactly that. Also, "Hermes's approval of risky commands still applies" is too broad. ADR 0092, as corrected on 2027-01-02, says marked commands run unchecked in the turn after a background command or delegated work. The next bullet of 0094 says such turns can read the answer. The operator accepts this record, so it has to be right.
- **f4** (not blocking). Step 5 shows a first question and step 6 a decision. Neither says that you can ask a follow-up in the same chat and that Hermes continues the conversation.
- **f5** (not blocking). `applications/cluster-maintainer/README.md` lines 22 and 23 are now out of date.

## Notes

- After the apply, the cluster maintainer's playbook must run too. Until the analyst has the new callers file, it answers Hermes with 401.
- The same README says each new conversation starts from the last report. With the daily report off, the code sends no opening. That was wrong before this ticket.
