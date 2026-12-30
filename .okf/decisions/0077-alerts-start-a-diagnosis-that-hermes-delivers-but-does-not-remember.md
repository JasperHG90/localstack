---
type: decision
title: "ADR 0077: Alerts start a diagnosis that Hermes delivers but does not remember"
description: "A critical OpenObserve alert makes the diagnostician investigate. Hermes sends the result to Telegram and keeps it out of its chat history."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-30T09:45:21Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/diagnostician"
  - resource: "deployments/applications/services/hermes/config.yaml"
  - resource: "deployments/applications/openobserve/alerts"
  - resource: "deployments/applications/services/agentgateway/gateway.yaml"
related:
  - /decisions/0050-openobserve-alerts-are-json-files-in-git-pushed-on-every-apply-and-send-to-telegram.md
  - /decisions/0069-the-cluster-maintainer-stands-alone-and-splits-its-agents-by-credential.md
  - /decisions/0075-the-orchestrator-reports-to-the-operator-through-hermes-s-webhook.md
  - /decisions/0076-every-agent-may-ask-the-orchestrator-and-only-the-operator-s-words-reach-its-model.md
  - /proposals/alerts-trigger-a-diagnosis.md
verified:
  - by: human:JasperHG90
    at: 2026-12-30T09:48:53Z
---

# ADR 0077: Alerts start a diagnosis that Hermes delivers but does not remember

## Context

An alert on Telegram says that something is down, and the operator then has to
find out why. The diagnostician can answer that, but only when someone asks.
OpenObserve can call it, but a diagnosis takes up to eight minutes and
OpenObserve does nothing with the answer.

Hermes already delivers the maintainer's reports (ADR 0075). It stores each one as
a message of the operator, because some model providers refuse two assistant
messages in a row. That is safe for text that code wrote. A model that read raw
logs writes a diagnosis, and a log line can steer that model.

### Who this affects

The operator, who gets the diagnosis. Anyone who changes an alert, the
diagnostician or the webhooks of Hermes.

## Decision

A critical alert in OpenObserve calls the diagnostician through agentgateway. The
diagnostician investigates, and its code sends the cause and the next step to a
webhook of Hermes. Hermes passes the text on to Telegram and keeps it out of the
chat's history.

The operator gets a cause without asking, and no log line speaks to Hermes as the
operator.

Rejected:

- **A relay job between the two.** It is one more program to run.
- **A Telegram token for the diagnostician.** Hermes already delivers reports.
- **Hermes's model starts the diagnosis.** A model can skip the call.
- **The maintainer gets the diagnosis.** It writes to a public repository (ADR
  0069), and it cannot change the cluster.

Requirements:

- The alert **MUST** still go to Telegram directly.
- The new route in Hermes **MUST** set `deliver_only` and **MUST NOT** set
  `mirror_to_session`.
- The route **MUST** have a secret of its own. With the maintainer's secret the
  diagnostician could write to the route that Hermes remembers.
- Code **MUST** send the report. The model **MUST NOT** get a tool for it.
- The report **MUST** pass the filter for Hermes, which withholds copied log text
  and secrets.
- The diagnostician **MUST NOT** contact the maintainer. Code **MAY** add a line
  that suggests updating one component on the maintainer's list. The operator
  starts it.
- The diagnostician **MUST** run one alert diagnosis at a time and **MUST** limit
  how often one alert starts one.

## Consequences

### What becomes easier

- The operator reads a likely cause next to the alert.
- One message to Hermes starts a suggested update.

### What becomes harder

- Hermes has to ask the diagnostician again when the operator has a question.
- The diagnostician holds one more secret.

### Risks we accept

- There is no diagnosis while OpenObserve, agentgateway, the board, the model or
  Hermes is down.
- A diagnosis can be wrong, and a log line can steer it. Nothing acts on it.
- Any process on OpenObserve's node can start a diagnosis through the local gateway
  proxy.

## Revisit when

- Hermes can store a message as another program's words.
- The operator wants an agent to restart jobs.
