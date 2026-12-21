---
type: decision
title: "ADR 0068: Prompts are guarded inline by a Go webhook with one YAML policy per guard"
description: "agentgateway asks llm-guard, our own Go service, about each prompt; every guard is one YAML file, and all go to one model in one call."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-21T10:08:17Z
status: stable
sources:
  - resource: "applications/llm-guard"
  - resource: "deployments/applications/services/llm-guard/policies"
  - resource: "deployments/applications/services/agentgateway/gateway.yaml"
related:
  - /decisions/0067-the-moderation-guard-runs-as-openobserve-scorers-on-one-message-per-call.md
  - /prototypes/content-moderation-with-a-decision-model/README.md
verified:
  - by: human:JasperHG90
    at: 2026-12-21T10:57:44Z
---

# ADR 0068: Prompts are guarded inline by a Go webhook with one YAML policy per guard

## Context

The shadow guard in OpenObserve ([ADR
0067](/decisions/0067-the-moderation-guard-runs-as-openobserve-scorers-on-one-message-per-call.md))
scores a call after it ended, so it can never stop one. To block a prompt, the
check must run before the model gets it. agentgateway can ask a webhook about
each prompt. The operator wants to add and remove guards without touching code.

### Who this affects

Everyone who calls a chat model through agentgateway, whose calls now wait for a
check. The operator, who writes the policies. The Mac, which runs d1.

## Decision

agentgateway calls `llm-guard`, a small Go service we host beside it. Each
guard is one YAML file with a question, a threshold and an action. llm-guard
asks one model all the questions in one call.

One call is enough because the model scores each question on its own. On the
prototype's texts, asking together or one by one caught the same 20 of 21, with
5 and 4 false alarms out of 15. One call per guard would cost 12 calls per
prompt, so we do not offer it as a setting. Baking the questions into the
binary was rejected, because a change would need a new image. agentgateway's
built-in guards were rejected for this: they match patterns or call a cloud
service.

- A guard **MUST** be one file in `services/llm-guard/policies/`, and a bad file
  **MUST** stop the service at start.
- All policies **MUST** use the one model set in the jobspec, for now.
- The model **MUST** receive the newest user message and never the history.
- llm-guard **MUST NOT** log message text.
- The hook **MUST** fail open, and **MUST** stay in `audit` until the operator
  decides to block.
- llm-guard's own calls **MUST NOT** be guarded.

## Consequences

### What becomes easier

- Adding or removing a guard is one file and one apply.
- Blocking starts with one line in `gateway.yaml`.
- The cost of blocking, in time and in false alarms, shows before anyone is
  blocked.

### What becomes harder

- Each chat call waits for d1: 0.35 to 0.7 seconds in five tries, and 3 when d1
  is slow.
- One more service and sidecar run on radxa, which is short on memory.
- Prompts are scored twice while the shadow guard also runs.

### Risks we accept

- With the Mac asleep, no prompt is checked.
- Replies, tool results and `/v1/completions` are not checked, and text past
  8,000 characters is not read.
- d1 raises false alarms, so blocking on it now would refuse harmless prompts.

## Revisit when

- The audit shows a policy clean enough to block on.
- One policy needs another model, which adds a `model` field to its file.
- Replies must be checked before the caller sees them.
