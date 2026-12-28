---
type: decision
title: "ADR 0076: Every agent may ask the orchestrator, and only the operator's words reach its model"
description: "Any agent gets the cluster maintainer's last report over A2A. Hermes may start fixed work. Only the operator's messages reach the orchestrator's model."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-28T11:12:49Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/orchestrator/request.go"
  - resource: "deployments/applications/variables.tf"
  - resource: "deployments/applications/services/hermes/ask_maintainer.py"
related:
  - /decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md
  - /decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md
verified:
  - by: human:JasperHG90
    at: 2026-12-28T12:41:30Z
---

# ADR 0076: Every agent may ask the orchestrator, and only the operator's words reach its model

## Context

The orchestrator took messages from the operator's token only, on the LAN or the
tailnet. The operator could not reach it from a phone, and no other agent could
ask what the maintainer was doing. Hermes is on the operator's Telegram, but it
can read private logs through the diagnostician, and what the maintainer files
is public.

The operator could not rely on the answers either. On 2026-12-28 the
orchestrator's model said that a check had started, called no tool, and nothing
ran.

### Who this affects

The operator. Anyone who runs an agent with a token for agentgateway. Anyone who
changes what the orchestrator answers.

## Decision

Every caller that agentgateway knows may ask the orchestrator over A2A. Only the
operator talks to its model. Any other caller gets text from code: the last
report, and whether the maintainer is working. Hermes may also send `check`, or
`update` and a component's name.

Text that no model reads cannot steer one, and a fixed word cannot carry a log
line to a public issue.

Rejected:

- **A model that answers every agent.** Any agent could then steer the program
  that starts public work.
- **Free text from Hermes.** ADR 0069 keeps private logs away from the
  maintainer.
- **A list of agents.** Each new agent would need a token on the board before it
  could read a report that holds nothing private.
- **A stricter prompt.** A model can ignore it.

Requirements:

- A message from any caller but `operator` **MUST NOT** reach a model.
- The answer to such a caller **MUST** hold only text that code wrote, and
  **MUST NOT** hold an error's text.
- The orchestrator **MUST** compare a component's name with its own list before
  it sends anything to the maintainer.
- A caller without a token of its own **MUST NOT** start work.
- Every answer of the model **MUST** end with a line from code that says what
  the maintainer is doing.

## Consequences

### What becomes easier

- The operator asks for a report or a check on Telegram.
- A new agent can ask what the maintainer did without a change to the board.
- A false start is visible in the same answer.

### What becomes harder

- An agent that wants anything but the report needs a new fixed request in code.
- The callers without a token of their own share one name in the orchestrator's logs
  and metrics. Whoever knows a task's id can read or cancel it. So the orchestrator
  lists no tasks and does not keep their messages.

### Risks we accept

- Every platform of Hermes has the tool, so a misled Hermes can start a check.
  The maintainer does one thing at a time, and files at most 20 items per run.

## Revisit when

- An agent that the operator does not run gets a token for agentgateway.
- The maintainer files something that is not public.
