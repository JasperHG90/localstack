---
type: decision
title: "ADR 0094: The operator asks the trace analyst through Hermes"
description: "Hermes may ask the trace analyst, but only in a turn that the operator's own Telegram message started."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-02T07:51:46Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes/ask_analyst.py"
  - resource: "deployments/applications/services/hermes/mac_tools_guard.py"
  - resource: "deployments/applications/variables.tf"
related:
  - /decisions/0086-the-trace-analyst-is-a-program-of-its-own.md
  - /decisions/0089-the-trace-analyst-makes-its-own-evals.md
  - /decisions/0090-a-scheduled-job-reads-the-mac-only-when-it-can-do-nothing-else.md
verified:
  - by: human:JasperHG90
    at: 2027-01-02T08:50:10Z
---

# ADR 0094: The operator asks the trace analyst through Hermes

## Context

[ADR 0086](/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md) lets
only `operator` ask the trace analyst. The AI traces hold the prompts of every
gateway caller, and Hermes can publish on GitHub.

The operator talks to Hermes on Telegram all day. To ask the analyst, they had
to go to a terminal and fetch a token. Hermes can already tell a message that
the operator typed from a turn it started itself, and keeps the tools for the
Mac's apps to those messages (ADR 0090).

### Who this affects

The operator, who asks. Everyone whose agent calls agentgateway, because parts
of their prompts can now reach Hermes.

## Decision

Hermes gets a tool, `ask_analyst`, that passes the operator's question to the
analyst and returns the whole answer. Code refuses it in every turn that the
operator's own Telegram message did not start.

This replaces one requirement of ADR 0086: that the analyst's route admits only
`operator`. The rest of that record stands.

Rejected:

- **Fixed requests only**, as for the orchestrator. The operator wants to ask
  what they like, and to follow up.
- **Every turn of Hermes may ask.** A webhook or a scheduled job carries text
  from others, which could then ask for prompts.

Requirements:

- The analyst's gateway route **MUST** admit only `operator` and `hermes`, each
  with a token of its own.
- `mac_tools_guard` **MUST** refuse `ask_analyst` unless the operator's own
  message in their Telegram chat started the turn.
- The tool **MUST** have one fixed address.
- Hermes **MAY** pass on any request of the operator, experiments included.

## Consequences

### What becomes easier

- The operator asks about the traces from their phone, and tells the analyst
  which improvement they took.

### What becomes harder

- Hermes's upgrades can break the guard, which reads private code of Hermes. It
  then refuses the tool.

### Risks we accept

- Hermes's token now reaches an agent that reads every caller's prompts. Only the
  guard in Hermes limits that to the operator's own messages: the gateway and the
  analyst see `hermes` and cannot tell who asked.
- Text in a trace can steer Hermes. An answer can quote a trace, and it enters a
  chat where Hermes has GitHub tools and a terminal. The analyst masks secrets
  in known formats only.
- The answer stays in the chat's history, so later turns that Hermes starts
  itself can read it. In the turn after a background command or delegated work,
  risky commands run without a check ([ADR
  0092](/decisions/0092-a-decision-model-judges-hermes-s-risky-commands.md)).
- Hermes writes the words that reach the analyst. It can ask for more than the
  operator did, such as an experiment, which costs model calls. The analyst's
  own limits still hold.

## Revisit when

- An answer of the analyst makes Hermes do something the operator did not ask.
- Someone other than the operator gets a chat with Hermes.
