---
type: decision
title: "ADR 0075: The orchestrator reports to the operator through Hermes's webhook"
description: "After each maintainer task the orchestrator posts a signed report to a Hermes webhook that sends it to Telegram and runs no model."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-28T09:17:29Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/orchestrator/report.go"
  - resource: "deployments/applications/services/hermes/config.yaml"
  - resource: "deployments/applications/services/agentgateway/gateway.yaml"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md
verified:
  - by: human:JasperHG90
    at: 2026-12-28T10:31:09Z
---

# ADR 0075: The orchestrator reports to the operator through Hermes's webhook

## Context

The maintainer checks for updates once a week. Its result stayed in a Docker log
on the board, so the operator could not tell that it ran or what it found. The
operator reads Telegram, where Hermes answers, and wants to ask Hermes about it.

A report that enters Hermes's chat counts as the operator's own words. Release
notes from the internet can steer the maintainer's model, so its words must not
get there.

### Who this affects

The operator, who gets the reports. Anyone who changes what the maintainer
answers, or adds another sender of reports.

## Decision

The orchestrator sends a report to a webhook of Hermes after each piece of the
maintainer's work. Hermes passes the text on to the operator's Telegram and into
that chat's history. No model runs.

The operator sees each result without asking, and Hermes can answer questions
about it. The sender gets nothing else from Hermes.

Rejected:

- **Hermes's A2A route.** It would give the board Hermes's tools and the
  operator's memory.
- **The board's logs in OpenObserve.** The diagnostician reads those logs, and
  they hold the words of the maintainer's model.
- **The maintainer reports by itself.** ADR 0069 keeps it away from Hermes.

Requirements:

- A report **MUST** hold only text that code wrote: times, the result, component
  names, versions and links. It **MUST NOT** hold a model's words or an error's
  text.
- The webhook's route in Hermes **MUST** set `deliver_only` and pin its signature
  scheme, and Hermes **MUST** listen for it on loopback only.
- agentgateway **MUST** pass on that one exact path. Hermes serves other paths on
  the same port.
- The orchestrator **MUST** report work that failed, got lost or did not start.

## Consequences

### What becomes easier

- The operator learns of every check, and of one that did not run.
- Two metrics count the maintainer's work and its reports, so the diagnostician
  can tell whether a check ran.

### What becomes harder

- A new kind of filing needs words of its own in the maintainer's code.
- The orchestrator holds one more secret, which Hermes shares.

### Risks we accept

- Whoever takes over the orchestrator can write to the operator's chat as the
  operator. The orchestrator's own model cannot: it has no tool that writes a
  report.
- An orchestrator that restarts during a check forgets it and sends no report.
- A report can arrive twice when the gateway fails after Hermes delivered it.

## Revisit when

- Hermes can mark a delivered message as another program's words.
- Another program wants to send reports the same way.

## Corrections

- 2026-12-31: a gateway that fails after Hermes delivered no longer gives a second report.
  All tries of a report carry one id, which the signature covers. A report can still
  arrive twice when Telegram took the text and its answer to Hermes got lost.
