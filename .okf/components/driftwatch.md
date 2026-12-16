---
type: component
title: driftwatch, out of the cluster until it is reworked
description: "driftwatch was a daily canary that scored the embedding and rerank models. Its job, dashboard and alerts were removed on 2026-12-16 so it can be reworked. Keeps what a new version should know, and what was left in place."
tags: [driftwatch, retrieval, canary, embark, history]
status: deprecated
generated:
  by: claude-opus/5.5
  at: 2026-12-16
sources:
  - id: driftwatch-readme
    resource: applications/driftwatch/README.md
  - id: infra-services
    resource: deployments/infrastructure/services.tf
---

# driftwatch, out of the cluster until it is reworked

driftwatch embedded and reranked 30 fixed questions a day and published how well
the two models did. It ran on radxa from 2026-09-08 to 2026-12-16, when the
operator took it out to change it. Until it is back, nothing notices an
embedding or rerank model that got worse.

## What is left

- The source, tests and gold sets, in `applications/driftwatch/`.
- The `driftwatch_data` volume on radxa with the baseline vectors, declared in
  the infrastructure root and mounted by nothing.
- The last jobspec, dashboard and alerts, in git at `e355b0597`.

Terraform does not remove the ufw rules for port 8010 on radxa, or the
`Retrieval Quality` dashboard and eight alerts already in OpenObserve.

## What a new version should know

- **Call embark directly, or know why not.** The canary measures the model, so a
  gateway fault must not look like a worse model. embark's firewall admits radxa.
- **Keep it off the Jetson**, the node it measures.
- **The fixed rerank pool is what says which model moved.** A reranker scored on
  the embedder's own shortlist moves when the embedder does.
- **A new model with the same vector width does not reset the baseline.** Drift
  fires until `baseline.npz` is deleted. A new width or document count resets it
  without a word.
- **The first run takes minutes**, so the health check must not wait for it.
- **Alert windows follow the schedule.** The old ones waited 26 hours for two
  daily runs to agree.
