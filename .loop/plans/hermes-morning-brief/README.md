---
type: plan
title: 'Plan: hermes-morning-brief'
description: "The operator's morning brief also covers their Mac: calendar, mail, chats, reminders and voice memos."
slug: hermes-morning-brief
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-reads-aloud, hermes-sends-mail]
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:40:25+00:00'
---

# hermes-morning-brief

Relayed from: none

## Intent

On 2026-12-31 the operator allowed scheduled jobs to read their Mac's mail, calendar, chats and voice memos, with the
result going only to their Telegram, and asked to put this into the morning brief they already have.

Today that brief is a newspaper in PDF, built on weekdays by the job `daily-brief-daily` and on Sundays by
`weekly-brief-sunday`. Both have a terminal with internet in the sandbox. The plugin `mac_tools_guard` refuses the
`mac` tools to every scheduled job, because a mail can hold instructions for the model.

A mail must never reach a job that has a terminal. So the brief gets a second part, a job of its own: `morning-brief` has
the reading tools of `mac` and nothing else, and sends one message. The newspaper job stays as it is and sends the PDF.
Neither job reads the other's answer.

The message has these parts, and leaves out an empty one:

- Today: events, and reminders that are due or late.
- Mail that needs you: at most five, each with the sender, the subject and what it asks.
- Waiting for your reply: people who asked something in mail or a chat and got no answer.
- From your voice memos: what new memos ask to do.

The operator acts on it in the chat, for example "draft a reply to the mail from X". Hermes then reads that mail itself.
The brief is not stored in the chat (`attach_to_session` stays off): Hermes would store it as the operator's own words, and
strangers' mail shaped that text.

The three housekeeping jobs for memory, insights and projects deliver nothing when they succeed, and still report a
failure to Telegram (`deliver: local` with `failure_deliver: telegram`). The meeting digest stays. That takes the weekday
messages before 07:30 from five to three.

The plugin decides by what a job can do, so a new or changed job cannot get around it:

- It finds the job with `ctx.current_cron_execution()`, and refuses when there is none, or when Hermes's record of the run
  cannot be read, for example after an update.
- The job may call `mac` only when its record names `mac` as its only toolset, takes no other job's answer, and delivers
  only to the operator's Telegram. A record that changed after the run began is refused, because the agent keeps the tools
  it started with.
- It may call only the reading tools, by exact name.
- No scheduled job may call `session_search`. It finds every earlier session, so a job with a terminal could read the
  brief there. It can already find what Hermes read on the Mac in the operator's chat, so this closes a gap of today.
- No job may take the answer of a job that reads the Mac (`context_from`): refused when a job is created or changed, and
  the brief does not run while such a job exists.
- No model may change or run the brief's job itself, except in the operator's Telegram chat.

Hermes puts a tool result over 50,000 characters, or the largest ones when one round of calls passes 200,000, in a file
in the sandbox. So MacTools cuts each answer at 30,000 characters and says so, and the plugin allows a scheduled job six
`mac` calls in one round (`api_request_id`). That is at most 180,000.

One gap stays: the dashboard, the API and the command line change jobs without the plugin. No model reaches them,
because `computer_use` is off for all of Hermes. The next run of the brief notices such a change, but a new reader could
take the last answer before that.

Link previews are off for all of Hermes's Telegram messages, and the brief holds no links: a link that a mail made the
job write could carry private text out.

Hermes's `/cron add` cannot name toolsets. A script of ours creates or updates the job with Hermes's own Python.

An evening message and watching a thing until a date are not in this ticket.

## Problems

- P1: The morning brief does not know the operator's day, mail, chats or voice memos.
- P2: Five scheduled messages arrive on a weekday morning.
- P3: A scheduled job with a terminal can find what Hermes read on the Mac, through `session_search`.
- P4: ADR 0081 forbids what the operator now allows.

## Goals

- G1: One message in the morning tells the operator what needs them.
- G2: What Hermes reads on the Mac reaches no scheduled job that can send it on.

## Outcomes

### O1: The plugin lets only a job that can do nothing else read the Mac, and keeps its text from other jobs
- kind: behaviour
- goal: G2
- fixes: P3
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`, `applications/mac-tools/server.py`, `cli/tests/test_mac_tools.py`
- checked by: tests with job records that each break one condition, a test of each limit on size, and a test for `session_search` and `context_from`
- seen by: operator

### O2: The operator gets a morning message about their Mac
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/hermes/morning_brief.py`, `deployments/applications/services/hermes/config.yaml`, `docs/how-to/let-hermes-use-your-mac-apps.md`
- checked by: tests of the job's record against the plugin, and one live run recorded with counts and states only
- seen by: operator

### O3: The housekeeping jobs report only failures
- kind: support
- goal: G1
- fixes: P2
- needs: O2
- touches: `new:applications/hermes/morning_brief.py`
- checked by: the jobs' records after the change, and their next run
- seen by: operator

### O4: A decision record says which scheduled jobs may read the Mac
- kind: support
- goal: G2
- fixes: P4
- needs: O1
- touches: `new:.okf/decisions/0088-a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md`, `.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`, `.okf/components/hermes.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: The hook cannot tell which job runs, or a job limited to `mac` still gets other tools. Settled: it gets only
  `mac`, also through `tool_call`, and the plugin can read the job's id (spike:hermes-morning-brief/1).
- R2: The brief depends on the newspaper: a job without a terminal cannot be relied on to attach the PDF
  (spike:hermes-morning-brief/2), and the newest answer of another job can be an old one. Settled: the newspaper job keeps
  sending the PDF itself, which works today (spike:hermes-morning-brief/5), and the brief takes no other job's answer.
- R3: A link preview could send private text out. The setting turns previews off for every text message
  (spike:hermes-morning-brief/3).
- R4: The brief's text reaches a job with a terminal. It does through `session_search`, `context_from` and large results
  (spike:hermes-morning-brief/4). So the plugin refuses the first two, which a hook can do
  (spike:hermes-morning-brief/6), and results stay small.
