---
type: decision
title: "ADR 0092: A decision model judges Hermes's risky commands"
description: "A decision model on the lab's gateway judges risky commands in Hermes's chats, and the operator decides when it does not approve."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2027-01-01T21:33:27Z
status: stable
sources:
  - resource: "deployments/applications/services/hermes/config.yaml"
  - resource: "deployments/applications/services/hermes/approval_no_fallback.py"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
  - /decisions/0082-hermes-may-run-the-operator-s-shortcuts-after-it-asks.md
  - /prototypes/content-moderation-with-a-decision-model/README.md
verified:
  - by: human:JasperHG90
    at: 2027-01-02T01:39:57Z
---

# ADR 0092: A decision model judges Hermes's risky commands

## Context

Hermes ran every command its model wrote, without a check. It has a list of risky patterns, such as
a recursive delete, but asking the operator about each match would teach them to tap without
reading. The plugin `hermes-jev-approvals` lets a decision model judge those commands first.

### Who this affects

The operator, who now gets a question in a chat with Hermes, and other agents that send Hermes a
task.

## Decision

`ollama/clef:27b`, which the lab's gateway reaches on Ollama Cloud, judges each command that Hermes
marks as risky in a chat. The operator decides when it does not approve.

In a test it approved none of 23 destructive commands, and left 6 of 22 harmless ones to the
operator (spike:hermes-jev-approvals/2). `local/d1-2B-MLX-4bit` approved 2 of the 23, so we rejected
it, although it runs in the lab. TypeSafe's own service would be one more company that sees the
commands. Ollama Cloud sees them already, because Hermes's chat model runs there. Asking the
operator about every marked command was the last option.

- An outage of the model **MUST** leave the command to the operator. Hermes would let its chat
  model decide, so the plugin `approval_no_fallback` **MUST** be on.
- The gateway's key for this **MUST** allow that one model only.
- The plugin's thresholds **SHOULD** stay as they come: two destructive commands were stopped by
  them alone (spike:hermes-jev-approvals/3).
- Turns without a person run marked commands unchecked, by the operator's choice: scheduled jobs,
  webhooks and turns that Hermes starts itself.
- The sandbox stays the barrier (ADR 0066). A tool **MUST NOT** get more rights because this check
  exists.

## Consequences

### What becomes easier

- The operator sees a destructive command before it runs.
- Most harmless marked commands run without a question.

### What becomes harder

- A marked command waits about two seconds for the model, and up to five minutes for the operator.
  Without an answer, Hermes refuses it.
- In an outage, every marked command in a chat becomes a question, after about 26 seconds at most
  in the test. A model that answers slowly took 46 seconds in one case.

### Risks we accept

- **There is a way round the check.** A model that was refused can start a background command or
  make a scheduled job. The refused command then runs unchecked in the turn that follows.
- No model judges a command that matches no pattern.
- The model can approve a destructive command that the test did not have.
- The gateway's traces store each judged command, and the plugin logs it in Hermes's data folder
  with its secrets masked.
- After `Session` or `Always` on a question, Hermes runs later commands of that pattern unchecked.

## Revisit when

- Hermes can let the model judge commands in turns without a person too.
- The model approves a destructive command, or the operator taps without reading.
- Another model does better on the same commands.

## Corrections

- 2027-01-02: of the turns that Hermes starts itself, only the one after a background command or
  delegated work runs marked commands unchecked. In a run of Hermes 1.1.2, the model judged those of
  `/loop`, and Hermes asked the operator about the rest.
