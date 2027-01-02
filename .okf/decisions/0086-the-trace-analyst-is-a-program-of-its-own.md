---
type: decision
title: "ADR 0086: The trace analyst is a program of its own"
description: "A fourth program on the cluster maintainer's board reads the AI traces and reports on them every day. It holds no credential that can publish."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T13:33:08Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/analyst"
  - resource: "applications/cluster-maintainer/compose.board.yaml"
  - resource: "deployments/applications/secrets.tf"
  - resource: "deployments/applications/services/hermes/config.yaml"
related:
  - /decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md
  - /decisions/0070-cluster-maintainer-programs-limit-themselves-with-landlock-and-seccomp.md
  - /decisions/0072-the-cluster-maintainer-runs-on-a-risc-v-board-outside-nomad.md
  - /decisions/0077-alerts-start-a-diagnosis-that-hermes-delivers-but-does-not-remember.md
verified:
  - by: human:JasperHG90
    at: 2026-12-31T14:44:49Z
---

# ADR 0086: The trace analyst is a program of its own

## Context

The lab's agents send their traces to OpenObserve, and nobody reads them. The
operator wants to know which calls fail, what is slow or costly, and what would
improve it.

The diagnostician already reads OpenObserve, but its login may not read traces.
They hold the prompts of every gateway caller, and Hermes, which can publish on
GitHub, may ask the diagnostician (ADR 0069).

Reading traces means sending text from them to a model. On 2026-12-31 the
operator allowed that text to go to `ollama/deepseek-v4.1-flash`, which runs
outside the lab.

### Who this affects

The operator, who gets a report every day. Everyone whose agent calls
agentgateway, because this program reads their tool calls.

## Decision

A fourth program, the analyst, runs on the cluster maintainer's board. Code
counts over 24 hours of traces, a model explains the counts, and Hermes delivers
the report to Telegram. Only the operator can ask it.

A program of its own keeps the traces away from every credential that can
publish.

Rejected:

- **The diagnostician does it.** It would need a login for the traces, and
  Hermes can ask it.
- **A Hermes cron job.** Hermes holds a GitHub token and many tools, and text in
  a trace could steer it.
- **A job in Nomad.** The board already has the sandbox and the proxy.

Requirements:

- The analyst **MUST NOT** hold a credential for GitHub, Nomad or another agent.
- Its OpenObserve login **MUST** read only the traces and the evaluation scores.
- Its gateway route **MUST** admit only `operator`.
- Its report **MUST** go to a Hermes route with a secret of its own that does
  not set `mirror_to_session` (ADR 0077).
- Code **MUST** send the report and **MUST** withhold copied trace text and
  secrets from it. The model **MUST NOT** get a tool for sending.
- Code **MUST** mask secrets in trace text before the model sees it.
- An agent's program **MUST NOT** contain the code of another agent.

## Consequences

### What becomes easier

- Failing tools and costly sessions reach the operator without a question.

### What becomes harder

- The board runs two more containers and holds more credentials.
- The analyst and the diagnostician do not share what they remember.

### Risks we accept

- Parts of prompts and tool results reach a model outside the lab. The program's
  own masking is the only protection to count on: the gateway masks the same
  formats and no more. Both catch known formats only, so a password in plain
  words gets through.
- Text in a trace can steer the report. It can also make the model save that the
  operator refused something, which later reports then omit.
- The report can repeat private text in other words.

## Revisit when

- A model in the lab is good enough.
- The analyst should change something itself, such as a prompt or a pull
  request.

## Corrections

- 2027-01-01: the operator turned the daily report off. `REPORT_AT` is optional and
  not set on the board, so the analyst only answers questions.
- 2027-01-02: [ADR
  0094](/decisions/0094-the-operator-asks-the-trace-analyst-through-hermes.md)
  replaces the requirement that the route admits only `operator`. Hermes may ask
  too, for the operator's own Telegram messages.
