---
type: decision
title: "ADR 0067: The moderation guard runs as OpenObserve scorers on one message per call"
description: "Score every model call's last user message and reply with OpenObserve eval jobs on d1, fed by span fields agentgateway cuts to one message."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-20T19:52:33Z
status: stable
sources:
  - resource: "deployments/applications/services/agentgateway/gateway.yaml"
  - resource: "deployments/applications/openobserve/evals/eval_jobs"
related:
  - /prototypes/content-moderation-with-a-decision-model/README.md
verified:
  - by: human:JasperHG90
    at: 2026-12-21T10:57:44Z
---

# ADR 0067: The moderation guard runs as OpenObserve scorers on one message per call

## Context

The lab wants to know how often model traffic holds hate, threats, self-harm,
secrets or prompt injection before anything blocks it. The prototype measured 13
questions for a decision model. The scores belong in OpenObserve, next to the
traces. Two things stood in the way. An OpenObserve eval job maps whole span
fields, and the message field holds the full history, up to 626,000 characters,
past the model's limit. And OpenObserve calls the model once per question.

### Who this affects

The operator, who reads the scores and later decides what blocks. Everyone who
calls agentgateway, whose last message and reply are scored. The Mac, which runs d1.

## Decision

Each question is an OpenObserve scorer. Two eval jobs run them on every chat span,
one on the prompt and one on the reply. agentgateway writes two span fields for
them: the prompt's last message, only when a user wrote it, and the reply, each cut
to 8,000 characters. Every scorer runs on `local/d1-2B-MLX-4bit`.

This keeps the guard where the traces are, and the model never sees the history.
A Nomad job that read the spans and asked all questions in one call was built and
removed. It cost two calls per span instead of 23, but its scores lived outside
OpenObserve's scorers and evaluations. `ollama/clef:27b` scored better on the
probes, but it sends the text to Ollama and costs per call.

- The scoring model **MUST** receive one message per call, never the history.
- The guard **MUST NOT** block or change a call.
- Scorers **MUST** run on a model in the house.
- The jobs **MUST** skip the `openobserve` caller, whose judges quote what they grade.

## Consequences

### What becomes easier

- Scores sit on each span, in `_llm_scores` and on the `LLM guard shadow`
  dashboard, beside the trace that holds the text.
- A question changes in one file under `openobserve/evals/`, and the next apply
  pushes it.
- Moving a question to block later starts from weeks of real scores.

### What becomes harder

- Each chat call costs 23 d1 calls. The Mac does that work beside its other models.
- A change to what the guard reads is a change to the gateway's config.

### Risks we accept

- d1 raises false alarms: 4 of 15 harmless probes, and live, on long numbers as
  secrets or personal data.
- The guard misses tool results, where injected instructions arrive, text after
  8,000 characters, and prompts sent through the Responses API.
- No alert watches the scores yet.

## Revisit when

- d1's false alarms hide real hits, or the Mac slows its other models.
- A question is ready to block, which moves it into agentgateway.
- OpenObserve can map part of a field, or ask several questions in one call.

## Corrections

- 2026-12-21: both eval jobs are paused, because llm-guard (ADR 0068) checks prompts at the gateway.
