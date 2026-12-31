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

A mail must never reach a job that has a terminal. So the brief gets a second step, and data moves one way:

1. The newspaper jobs run as they do now and send the PDF, with one line of text.
2. A new job, `morning-brief`, has the reading tools of `mac` and nothing else. Hermes gives it the first job's answer
   (`context_from`). It writes one message.

The message has these parts, and leaves out an empty one:

- Today: events, and reminders that are due or late.
- Mail that needs you: at most five, each with what it asks. Hermes drafts a reply when the operator asks for it.
- Waiting for your reply: people who asked something in mail or a chat and got no answer.
- From your voice memos: what new memos ask to do. The operator says which become a reminder or an event.
- In the paper: the headline.

The other morning reports, such as the memory and project jobs, also go into this message as one line each, or only
when they failed. That takes the weekday messages from five to two: the paper and the brief.

The plugin decides by what a job can do, so a new or changed job cannot get around it:

- It finds the job with `ctx.current_cron_execution()`, and refuses when there is none.
- The job may call `mac` only when its record names `mac` as its only toolset and delivers only to the operator's
  Telegram. A record that changed after the run began is refused, because the agent keeps the tools it started with.
- It may call only the reading tools, by exact name.
- No scheduled job may call `session_search`. It finds every earlier session, so a job with a terminal could read the
  brief there. It can already find what Hermes read on the Mac in the operator's chat, so this closes a gap of today.
- No job may take the answer of a job that reads the Mac (`context_from`): refused when a job is created or changed, and
  the brief does not run while such a job exists.
- No model may change or run the brief's job itself, except in the operator's Telegram chat.
- When Hermes's record of a run cannot be read, for example after an update, the plugin refuses.
- A `mac` result in a scheduled job stays under 50,000 characters, and five together under 200,000. Hermes puts a larger
  one in a file in the sandbox.

One gap stays: the dashboard, the API and the command line change jobs without the plugin. No model reaches them,
because `computer_use` is off for all of Hermes. The next run of the brief notices such a change, but a new reader could
take the last answer before that.

Link previews are off for all of Hermes's Telegram messages, and the brief holds no links: a link that a mail made the
job write could carry private text out. The brief also goes into the operator's chat session (`attach_to_session`), so
that "make the second one a reminder" works.

An evening message and watching a thing until a date are not in this ticket.

## Problems

- P1: The morning brief does not know the operator's day, mail, chats or voice memos.
- P2: Five scheduled messages arrive on a weekday morning.

## Goals

- G1: One message in the morning tells the operator what needs them.
- G2: What Hermes reads on the Mac in a scheduled job goes only to the operator's Telegram.

## Outcomes

### O1: A scheduled job that can only read the Mac and only reach the operator may use the reading tools
- kind: behaviour
- goal: G2
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes/mac_tools_guard.py`, `cli/tests/test_mac_tools.py`
- checked by: tests with job records that each break one condition, and one live run
- seen by: operator

### O2: The morning message covers the Mac and replaces the other morning reports
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/hermes/register-cron.sh`, `deployments/applications/services/hermes/config.yaml`, `docs/how-to/let-hermes-use-your-mac-apps.md`
- checked by: one live run, recorded with counts and states only
- seen by: operator

### O3: The decision records say which scheduled jobs may read the Mac
- kind: support
- goal: G2
- fixes: P1
- needs: O1
- touches: `.okf/components/hermes.md`, `.okf/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md`
- checked by: `kmctl check`
- seen by: operator

## Could invalidate this plan

- R1: The hook cannot tell which job runs, or a job limited to `mac` still gets other tools. Settled: it gets only
  `mac`, also through `tool_call`, and the plugin can read the job's id (spike:hermes-morning-brief/1).
- R2: A job without a terminal may not be able to attach the newspaper. It cannot, unless another job has just used the
  sandbox (spike:hermes-morning-brief/2). So the newspaper job keeps sending the PDF itself, which works today
  (spike:hermes-morning-brief/5).
- R3: A link preview could send private text out. The setting turns previews off for every text message
  (spike:hermes-morning-brief/3).
- R4: The brief's text reaches a job with a terminal. It does through `session_search`, `context_from` and large results
  (spike:hermes-morning-brief/4). So the plugin refuses the first two, which a hook can do
  (spike:hermes-morning-brief/6), and results stay small.
