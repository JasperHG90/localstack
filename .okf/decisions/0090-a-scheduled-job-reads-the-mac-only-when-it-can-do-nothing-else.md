---
type: decision
title: "ADR 0090: A scheduled job reads the Mac only when it can do nothing else"
description: "A scheduled job may read the operator's apps only when it has no other tool and only the operator gets its answer."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-01T11:37:08Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes/mac_tools_guard.py"
  - resource: "applications/hermes/morning_brief.py"
related:
  - /decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md
  - /decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md
verified:
  - by: human:JasperHG90
    at: 2027-01-01T11:37:09Z
---

# ADR 0090: A scheduled job reads the Mac only when it can do nothing else

## Context

[ADR 0081](/decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md) keeps
the Mac's apps for the operator's Telegram chat. The operator now wants a message each morning
about their day, mail, chats and voice memos.

A mail can hold instructions for the model. Most scheduled jobs have a terminal with internet,
so one that reads mail could send it on. A job can also read what another session saw, with
`session_search` or with `context_from`, which puts one job's answer in another's prompt.

### Who this affects

The operator, whose data this is. Anyone who adds or changes a scheduled job in Hermes.

## Decision

The plugin `mac_tools_guard` checks at each call what a job can do. The alternative was to add
`mac` to the newspaper job, which has a terminal.

- A job that reads the Mac **MUST** have `mac` as its only toolset, and **MUST NOT** take text from
  a script or another job.
- Its answer **MUST** go only to the operator's Telegram. It **MUST NOT** be stored in the chat,
  because Hermes stores it as the operator's own words (ADR 0077).
- It **MUST** call only the reading tools, by exact name, and at most six in one round. MacTools
  **MUST** keep each answer under 30,000 characters. Hermes puts larger results in a file in the
  sandbox, where other jobs have a terminal.
- Only the operator's Telegram chat **MAY** use `session_search`. A job can have its answer
  delivered to another chat of Hermes, whose model has a terminal too.
- No job **MAY** take the answer of a job that reads the Mac.
- Hermes **MUST NOT** have the toolset `computer_use`, which could open the dashboard.
- Only the operator's Telegram chat **MAY** change or run such a job through a model.
- When the plugin cannot read the record a run began with, it **MUST** refuse.

## Consequences

### What becomes easier

- The operator gets one message about their day, and no job with internet sees it.
- A job with a terminal can no longer search earlier chats for what Hermes read on the Mac.

### What becomes harder

- The record a run began with is in private code of Hermes. An update that moves it stops the
  message.
- Everyone but the operator's chat has to find earlier conversations in OpenViking.

### Risks we accept

- Text in a mail can make the message wrong or leave something out.
- In the operator's own chat, answers over 200,000 characters in one round still go to a file in
  the sandbox, where a job with a terminal could read it.
- The dashboard, the API and the command line change jobs without the plugin. The next run
  notices. Until then, a new reader could take the last answer.

## Revisit when

- Hermes can limit by itself what may read a job's answer.
- A scheduled job has to write to the operator's apps.

## Corrections

- 2027-01-01: the Telegram chat is not enough. Hermes also starts turns there by itself, for
  `/loop` or when a background process ends, and text from outside can steer those. So
  where this record says the operator's chat, it is now a turn that a message from the operator
  started. The rules for a scheduled job are the same.
