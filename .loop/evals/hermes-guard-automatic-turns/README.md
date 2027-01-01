---
type: eval
title: 'Eval: hermes-guard-automatic-turns'
description: 'Definition of done for hermes-guard-automatic-turns: 21 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:35:50+00:00'
slug: hermes-guard-automatic-turns
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 99c5e0611facdb5a68326a022db7a18d82fc9135d3d1f5a31dc03758097a86b1
  at: '2027-01-01T20:35:50+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A turn that a typed Telegram message started still uses everything the guard keeps for the operator.
  Fails when: With platform telegram, no scheduled job, and _SESSION_TURN_EVENT holding a message whose internal and inherit_channel_pin are both False, the hook does not return None for mcp__mac__events or session_search in every form of shapes(), for cronjob_manage with action run on the brief, or for delegate_task with action steer. To show that the message decides, it also fails when the same hook does not answer action 'block' for mcp__mac__events once that message has internal True. The builder writes this test. guard_in called with only its present arguments must give a typed message, so that tests from other branches keep working.
- r2: The guard refuses a Mac tool in a Telegram turn whose message is marked internal, such as a /loop tick.
  Fails when: With platform telegram, no scheduled job, and a turn message with internal True and inherit_channel_pin False, the hook does not answer action 'block' for mcp__mac__events in any one form of shapes(). The builder writes this test.
- r3: The guard refuses a Mac tool in a Telegram turn whose message is marked inherit_channel_pin, such as a later /goal round on Hermes's older path.
  Fails when: With platform telegram, no scheduled job, and a turn message with internal False and inherit_channel_pin True, the hook does not answer action 'block' for mcp__mac__events in any one form of shapes(). The builder writes this test.
- r4: The guard refuses a Mac tool in a Telegram turn that has no message.
  Fails when: With platform telegram, no scheduled job, and _SESSION_TURN_EVENT present but holding None, the hook does not answer action 'block' for mcp__mac__events in any one form of shapes(). The builder writes this test.
- r5: The guard refuses a Mac tool when the turn's message lacks a mark, and does not take a missing mark as off.
  Fails when: With platform telegram and no scheduled job, for any of three messages (no attribute internal and inherit_channel_pin False; internal False and no attribute inherit_channel_pin; neither attribute), the hook raises or does not answer action 'block' for mcp__mac__events in any one form of shapes(). The builder writes this test, parametrized over the three messages.
- r6: When an update of Hermes moved the private name, the guard refuses a Mac tool and says that Hermes did not say who started the turn.
  Fails when: With platform telegram, no scheduled job, and a gateway.session_context that has get_session_env but no _SESSION_TURN_EVENT, the hook raises, does not answer action 'block' for mcp__mac__events in any one form of shapes(), or answers with a message that lacks the words 'did not say who started'. The builder writes this test.
- r7: The guard refuses session_search in a Telegram turn that no message of the operator started.
  Fails when: With platform telegram and no scheduled job, in any of five states (internal True; inherit_channel_pin True; message None; a message without the two marks; no _SESSION_TURN_EVENT in the module), the hook raises or does not answer action 'block' for session_search in any one form of shapes(). The builder writes this test, parametrized over the five states.
- r8: The guard refuses a change or a run of a job that reads the Mac in a Telegram turn that no message of the operator started.
  Fails when: With platform telegram, no scheduled job, and the jobs BRIEF and NEWS stored, in any of the five states of r7, the hook raises or does not answer action 'block' for cronjob_manage on BRIEF, named by id or by name, with any of the actions update, run, run_now, pause, resume, remove, cancel and ' Update '. The builder writes this test, parametrized over the five states.
- r9: The guard refuses a direct delegate_task with the action steer, however Hermes lets it be spelled, in a Telegram turn that no message of the operator started.
  Fails when: With platform telegram and no scheduled job, in any of the five states of r7, the hook raises or does not answer action 'block' for delegate_task with subagent_id, message and any of the actions 'steer', 'STEER', ' Steer ' and '\tsteer\n'. The builder writes this test, parametrized over the five states.
- r10: The guard refuses a steer of delegated work inside tool_call in a Telegram turn that no message of the operator started.
  Fails when: With platform telegram and no scheduled job, in any of the five states of r7, the hook raises or does not answer action 'block' for tool_call that names delegate_task with the action 'steer' or ' Steer ', in any of four shapes: name and arguments at the top; a list under calls; calls as JSON text; arguments as JSON text. It also fails when a list under calls with a harmless call (terminal) before the steer is not blocked. The builder writes this test.
- r11: The refusal of steer is limited to Telegram: scheduled jobs and other chats still steer their own delegated work.
  Fails when: The hook does not return None for delegate_task with action steer, called directly or in tool_call, in a scheduled job (platform cron, HERMES_CRON_SESSION 1) or on platform email, a2a, desktop, api_server or cli, each with the turn message None and with internal True. To show that the refusal exists, it also fails when the same call on platform telegram with internal True is not answered with action 'block'. The builder writes this test.
- r12: Delegated work that a typed message started keeps the Mac's tools while an automatic turn runs in the same chat.
  Fails when: _SESSION_TURN_EVENT is a real contextvars.ContextVar. A context is copied while it holds a typed message, then the main context gets a message with internal True. The same registered hook, run for mcp__mac__events in a worker thread inside the copied context, does not return None, or run in the main context does not answer action 'block'. The builder writes this test.
- r13: An automatic turn in Telegram keeps every tool that the guard does not hold for the operator.
  Fails when: With platform telegram, no scheduled job, and a turn message with internal True, the hook does not return None for any of: each name in OTHERS, market_data and market_board in every form of shapes(); delegate_task called directly with no action, and with action list, stop, continue and spawn; cronjob_manage with action list, and with action update on NEWS. To show that the turn is an automatic one, it also fails when the same hook does not answer action 'block' for mcp__mac__events. The builder writes this test.
- r14: After an update of Hermes moved the private name, the tools that the guard does not hold for the operator keep working.
  Fails when: With platform telegram, no scheduled job, and a gateway.session_context without _SESSION_TURN_EVENT, the hook raises or does not return None for any of: each name in OTHERS in every form of shapes(); delegate_task called directly with no action and with action list; cronjob_manage with action list, and with action update on NEWS. To show that the name is missing for a judged call, it also fails when the same hook does not answer action 'block' for mcp__mac__events. The builder writes this test.
- r15: A message with both marks off does not open the operator's tools outside Telegram or in a scheduled job: the earlier checks stay.
  Fails when: With a turn message whose internal and inherit_channel_pin are both False, the hook does not answer action 'block' for mcp__mac__events or session_search in any one form of shapes(), or for cronjob_manage with action run on BRIEF, on platform email, a2a, desktop, api_server, cli or the empty platform without a scheduled job, or on platform telegram or cron with HERMES_CRON_SESSION 1 where the running job is NEWS. The builder writes this test.
- r16: The morning brief is judged by its own checks only, whatever the turn's message is.
  Fails when: In a scheduled run of BRIEF, with the turn message None, typed or internal True, or with no _SESSION_TURN_EVENT in the module, the hook does not return None for the first six mcp__mac__mail_read calls of one round, or does not answer action 'block' for the seventh, for mcp__mac__mail_draft, or for mcp__mac__mail_read when the run began as WIDER. The builder writes this first test. It also fails when one of the four existing tests of the brief that the command names fails; their assertions stay as they are.
- r17: Each refusal in an automatic Telegram turn tells the model to ask the operator for a new message in the chat.
  Fails when: With platform telegram, no scheduled job, and a turn message with internal True, the message of the refusal lacks the words 'new message' for any of: mcp__mac__events, session_search, cronjob_manage with action run on BRIEF, and delegate_task with action steer; or it lacks them for mcp__mac__events when the module has no _SESSION_TURN_EVENT. The builder writes this test.
- r18: The how-to tells the operator that a turn Hermes starts by itself cannot use the Mac, and that a new message can.
  Fails when: docs/how-to/let-hermes-use-your-mac-apps.md has no single paragraph that holds all of `/loop`, `/goal` and the words 'new message'. The builder writes this test.
- r19: The Hermes component page names the private code that the guard reads and what an update that moves it does.
  Fails when: The section "The Mac's apps" of .okf/components/hermes.md has no single list item that holds `_SESSION_TURN_EVENT`, `session_search`, `steer` and the word 'update'. The builder writes this test.
- r20: ADR 0081 and ADR 0090 each have a dated correction that says the guard now asks which message started the turn.
  Fails when: In either record, no list item under '## Corrections' that starts with a date as '- YYYY-MM-DD:' holds both the whole words 'turn' and 'message'. The builder writes this test.
- r21 (judgment): No text that describes the guard still says that being in the operator's Telegram chat is enough.
  Fails when: A sentence in the guard's docstring, in the description in mac_tools_guard.yaml, in the how-to, or in the component page's section on the Mac's apps still gives the Telegram chat as the only condition, without the operator's message, or contradicts what the guard does for delegated work, `/goal resume` or a message that joins a running automatic turn. The bodies of the two decision records are left as written and do not count.
