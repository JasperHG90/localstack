---
type: decision
title: "ADR 0082: Hermes may run the operator's shortcuts after it asks"
description: "Hermes may run a shortcut from one folder, although a shortcut can send or delete, because the operator is asked in Telegram first."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T00:39:41Z
status: stable
sources:
  - resource: "applications/mac-tools"
  - resource: "deployments/applications/services/hermes/config.yaml"
related:
  - /decisions/0081-hermes-reads-the-operator-s-apps-through-one-signed-app.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T00:40:50Z
---

# ADR 0082: Hermes may run the operator's shortcuts after it asks

## Context

ADR 0081 forbids Hermes's tools for the Mac to send or delete anything, because a mail or a
message can carry hidden instructions for the model. The operator wants Hermes to start their
own shortcuts too, such as one for the lights. A shortcut can do anything, and Hermes cannot see
what is in it.

Since version 1.1, Hermes can ask in Telegram before one tool runs. ADR 0081 named that as a
reason to look again.

### Who this affects

The operator, who fills the folder and answers the questions. Anyone who adds a tool that can
send, delete or buy.

## Decision

Hermes may run the shortcuts in one folder, `Hermes`, and the operator is asked before a run. The
folder limits what can run, and the question stops a run that the operator did not want.

Running without a question leaves only the folder between a hostile mail and a shortcut that
sends. A tool of our own for each automation would be safer, but each one is code to write. A
question before every `mac` tool would make people tap without reading.

- The tool **MUST** run only a shortcut that is in the folder `Hermes` at that moment.
- `approvals.tools` **MUST** hold `ask` for `mcp__mac__shortcuts_run`.
- The question **MUST** show the whole name and input of the shortcut. `mac_tools_guard` refuses a
  run whose question would be cut or masked, or has anything else in it.
- Every other rule of ADR 0081 still holds. A new tool that can send or delete **MUST** ask too.

## Consequences

### What becomes easier

- Hermes can start what the operator builds, without a new tool each time.
- A cron job or another agent cannot run a shortcut: nobody is there to answer.

### What becomes harder

- The name and the input together have to stay under 500 characters, without a phone number or
  anything that looks like a password: Hermes masks those in its question.
- The operator has to answer within five minutes, or the run is refused.
- A shortcut that stops for a person at the Mac gives no answer. The tool stops waiting after two
  minutes, and the shortcut may still finish.

### Risks we accept

- The question offers `Session` and `Always` too. After either, Hermes runs that shortcut with the
  same input without a question, also after the operator edited it. That is the operator's own
  choice, and the user page says so.
- The question shows a name, not what the shortcut does. A vague name can mislead.
- What a shortcut returns can steer the model, as a mail can.

## Revisit when

- Hermes can offer a question without `Session` and `Always`.
- A shortcut has to run while nobody can answer.
