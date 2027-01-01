---
type: decision
title: "ADR 0089: The trace analyst makes its own evals"
description: "When the operator asks, the trace analyst makes evals in OpenObserve and runs experiments with them. Its code holds the limits."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-31T20:49:29Z
status: stable
sources:
  - resource: "applications/cluster-maintainer/internal/analyst/evals.go"
  - resource: "applications/cluster-maintainer/internal/analyst/budget.go"
  - resource: "deployments/applications/secrets.tf"
  - resource: "deployments/applications/openobserve/evals"
related: []
verified:
  - by: human:JasperHG90
    at: 2026-12-31T22:08:33Z
---

# ADR 0089: The trace analyst makes its own evals

## Context

The analyst proposes improvements every day, and nobody measures whether one
helps. The operator wants it to make evaluations in OpenObserve and run
experiments.

This amends [ADR
0086](/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md) in two
places. Its login no longer only reads. The text that leaves the lab grows from
parts of prompts, sent to one model, to whole ones, sent to any `ollama/` model.
The operator allowed that on 2026-12-31, together with masked copies of real
prompts and tool calls in OpenObserve.

Those copies are permanent. OpenObserve v1.2.0 only hides a deleted item, and
the operator accepted that on the same day, for at most 200 items.

### Who this affects

The operator, who can now ask for an experiment. Everyone whose agent calls
agentgateway, because a whole prompt of theirs can be copied.

## Decision

In a conversation, the analyst can make score configs, scorers and prompts, copy
real calls into the dataset `analyst_items`, run experiments and try a prompt in
the playground.

Rejected:

- **The analyst writes files, and Terraform pushes them.** Each try would need a
  pull request, and the analyst may hold no GitHub credential.
- **Experiments in the daily report.** A trace could then start one unseen.
- **Invented examples only.** They miss the inputs on which agents fail.

Requirements:

- The daily report run **MUST NOT** get a tool that writes. It may propose an
  experiment.
- The role **MUST NOT** hold `AllowPut` or `AllowDelete` on `_all_default`. It
  gets:
  - `AllowPost` for score configs, scorers, experiments and the playground
  - `AllowGet` for scorers and experiments
  - `AllowGet` and `AllowPut` on the dataset `analyst_items`
  - `AllowGet` on the provider `agentgateway`
  - `AllowPost`, `AllowGet`, `AllowPut` and `AllowList` on the prompt folder
    `analyst`
  - `AllowList` on datasets, providers, experiments and prompt folders, to find
    an id by its name
- Every name and tag **MUST** start with `analyst_`.
- Prompts, scorers and experiments **MUST** use the provider `agentgateway` and
  a model that starts with `ollama/`.
- The dataset **MUST** stop at 200 items, deleted ones included. An experiment
  takes at most 100 model calls, and a UTC day at most 300. Retries by
  OpenObserve come on top.
- Code **MUST** copy an item without showing it to the analyst's model, and
  **MUST** leave out a call that holds a known form of secret.

Only the analyst's code holds the prefix, the models and the limits.

## Consequences

### What becomes easier

- A proposed improvement comes with measured scores.

### What becomes harder

- OpenObserve holds objects that are not in git.

### Risks we accept

- Text in a trace can steer a conversation into making objects or spending the
  day's calls. It cannot change the operator's evals.
- A password in plain words gets past the masking, stays for good and goes to
  the model.
- The role sees the names of the operator's datasets and prompts.

## Revisit when

- OpenObserve can erase an item.
- The analyst should score new traces on its own, or change a prompt that an
  agent uses.
