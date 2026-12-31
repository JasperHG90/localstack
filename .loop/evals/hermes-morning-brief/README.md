---
type: eval
title: 'Eval: hermes-morning-brief'
description: 'Definition of done for hermes-morning-brief: 11 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T21:17:06+00:00'
slug: hermes-morning-brief
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: ffff57d9d76176b43ace1dbf8dd74c00cec6e69ec92033347cc6235fa1bc9167
  at: '2026-12-31T21:17:06+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: A scheduled job may read the Mac only when its record gives it nothing but the `mac` tools, no other job's answer and no way out but the operator's Telegram, and no other job reads its answer.
  Fails when: In the new parametrized test test_only_a_job_that_can_do_nothing_else_reads_the_mac, with stand-ins for Hermes's current run, the record that run began with and the stored jobs, the guard's pre_tool_call hook does not answer with action `block` for mcp__mac__mail_read in one of these cases, each of which breaks one condition of the control record: enabled_toolsets is `mac` plus `terminal`; enabled_toolsets is missing; context_from names another job; deliver is an email address; deliver is a Telegram chat other than the operator's; deliver is the operator's Telegram plus a second target; failure_deliver is an email address; the stored record differs from the one the run began with, once where only the stored one is right and once where only the first one is right; another stored job names this job in context_from; there is no current run; reading the run's record raises an error. It also fails when the control case, a record with only `mac` that delivers to the operator's Telegram, is blocked.
- r2: The job that may read the Mac can call only the reading tools, by exact name.
  Fails when: In the new test test_the_brief_calls_only_reading_tools, in a run with the control record of r1 and a new api_request_id for each call, the guard's hook does not block one of these names after mcp__mac__: create_event, update_event, create_reminder, update_reminder, mail_draft, mail_send, spotify_control, shortcuts_run, read_aloud, stop_reading, list_resources, read_resource, list_prompts, get_prompt, or the invented mail_read_all; or it blocks one of events, reminders, mail_search, mail_read, messages_chats, messages_read, whatsapp_chats, whatsapp_read, signal_chats, signal_read, telegram_chats, telegram_read, voice_memos_search, voice_memos_read.
- r3: A scheduled job gets at most six Mac calls in one round.
  Fails when: In the new test test_a_scheduled_job_gets_six_mac_calls_a_round, in a run with the control record of r1, the guard's hook blocks one of the first six calls of mcp__mac__mail_read with the same api_request_id, does not block the seventh, or blocks the first call with the next api_request_id; or it blocks a seventh call with one api_request_id in the operator's Telegram chat, which is no scheduled job.
- r4: No answer of the Mac server is longer than 30,000 characters as Hermes holds it, and a cut answer says so.
  Fails when: In the new parametrized test test_an_answer_stays_small_as_hermes_holds_it, a tool that the server registers returns invented rows, and the test wraps its answer the way Hermes 1.1.2 does, json.dumps({"result": answer}, ensure_ascii=False), in a helper that names that version. It fails when the wrapped text is longer than 30,000 characters for one of: rows full of double quotes, rows full of backslashes, 100 rows of many short lines, rows of plain words, rows of non-ASCII letters, each far over the limit before the cut; when such an answer does not hold the word `cut`, which the invented rows do not hold; or when an answer whose wrapped text is under 30,000 characters is not exactly json.dumps(rows, ensure_ascii=False).
- r5: No scheduled job can search earlier sessions, and the operator's Telegram chat still can.
  Fails when: In the new test test_no_scheduled_job_searches_earlier_sessions, the guard's hook does not answer with action `block` for session_search in a scheduled run, called by name or through tool_call in each of the three shapes that test_the_guard_refuses_every_chat_but_telegram uses, also when the job has no `mac` toolset; or it blocks session_search in the operator's Telegram chat.
- r6: No job can be made or changed so that it takes the answer of a job that reads the Mac.
  Fails when: In the new parametrized test test_no_job_takes_the_answer_of_a_job_that_reads_the_mac, run in the operator's Telegram chat with stand-ins for Hermes's stored jobs and its repair of arguments, the guard's hook does not block cronjob_manage with action create, or with action update on another job, when context_from names the brief's job as its id, its name, a list with its id, a list with its id after another job's, or a list written as text; or does not block an update that gives `mac` or `mcp-mac` to a job that another job names in context_from. It also fails when the hook blocks a create whose context_from names only a job without `mac`.
- r7: Outside the operator's Telegram chat, no model can change or run the job that reads the Mac.
  Fails when: In the new parametrized test test_only_the_operators_chat_changes_the_brief, the guard's hook does not block cronjob_manage on the brief's job with action update, run, pause, resume or remove, or with ` Update ` in that spelling, from a scheduled run and from an email session; or it blocks action run on that job in the operator's Telegram chat, or action update of the schedule of a job without `mac` from a scheduled run.
- r8: The script applications/hermes/morning_brief.py leaves exactly one job morning-brief, and the guard lets that job read the Mac.
  Fails when: In the new test test_the_script_makes_one_brief_that_the_guard_lets_read, with a stand-in for Hermes's job store that also holds the invented jobs `daily-brief-daily` and `weekly-brief-sunday`, a first run of the script does not add exactly one job named `morning-brief`; a second run, after the test changed that job's prompt and toolsets, adds a job or does not restore both; the job has enabled_toolsets other than exactly ["mac"], a context_from, a script, or attach_to_session on; its prompt lacks one of `Today`, `Mail that needs you`, `Waiting for your reply`, `From your voice memos`; either newspaper job changed; or the guard's hook blocks mcp__mac__events in a run whose record is the one the script stored.
- r9: Hermes's Telegram messages carry no link previews.
  Fails when: In the new test test_telegram_shows_no_link_previews, telegram.extra.disable_link_previews in deployments/applications/services/hermes/config.yaml is missing or is not the boolean true.
- r10: A decision record says which scheduled jobs may read the Mac, and ADR 0081 points to it.
  Fails when: No file in .okf/decisions/ has a name ending in -a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md, ADR 0081 does not link to that name, or kmctl check fails.
- r11 (judgment): On the Mac, one run of morning-brief reads the operator's apps and sends one message about them to the operator's Telegram.
  Fails when: No spike under .loop/spikes/hermes-morning-brief/ after spike 6 records a run of the job that the script made, with this ticket's server, plugin and configuration live on the Mac; or the record does not say that the run ended without an error, that calls to calendar, reminders, mail, at least one chat app and voice memos were each allowed and answered, that exactly one delivery went to the operator's Telegram and none elsewhere, that the message held no link, at most five mails and no empty part, and that no Mac result of the run was written to a file in the sandbox; or the spike's files hold anything but counts and states, such as text from a mail, chat, event, memo or job prompt, a name, an address or an id.
