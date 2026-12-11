---
type: decision
title: "ADR 0054: Remove Tempo without a soak; OpenObserve is the only trace store"
description: "Tempo is removed on the operator's order of 2026-12-11 without the planned 7-day soak; Alloy sends every span only to OpenObserve."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T11:18:33Z
status: stable
sources:
  - resource: "deployments/infrastructure/services/alloy.hcl"
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/applications/storage.tf"
related:
  - /decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md
  - /decisions/0045-run-openobserve-enterprise-under-its-free-tier-eula-with-telemetry-on.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:25Z
---

# ADR 0054: Remove Tempo without a soak; OpenObserve is the only trace store

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Ticket `tempo-to-openobserve` moved every trace producer onto the Alloy on
its own node, and Alloy then wrote each span to both Tempo and OpenObserve.
Its follow-up planned a 7-day soak: Tempo would stay until both stores held
the same embark and openviking traces every day for a week. On 2026-12-11
the operator asked why Tempo was still running and ordered it removed at
once. By then OpenObserve held recent spans from embark, openviking and
bifrost, and only Alloy's exporter and Prometheus's scrape still read Tempo.
Grafana, its other reader, had been removed the same day, and with it
Tempo's three alerts.

### Who this affects

- The operator, who reads traces.
- Anyone who adds a service that exports spans.

## Decision

We removed Tempo on 2026-12-11 without the soak. Alloy now sends every span
to OpenObserve alone. The job, its bucket, SeaweedFS role and key, host
volume, firewall rules, scrape target and dash tile went with it.

The operator asked for it, and OpenObserve had held the same spans for days.
A week-long soak would have kept 768 MB reserved on ubuntu, a Raspberry Pi,
to confirm what the live check already showed. We rejected keeping Tempo as
a cold fallback, because a second trace store nobody reads drifts unseen. We
rejected sending producers straight to OpenObserve: the node-local Alloy
keeps the backend's address out of every producer.

- A service that exports spans **MUST** send them to the Alloy on its own
  node, at `127.0.0.1:4319` or `127.0.0.1:4320`.
- Alloy **MUST** export traces only to OpenObserve.
- A second trace store **MUST NOT** be added without a new record.

## Consequences

### What becomes easier

- One place to read traces.
- ubuntu frees 768 MB, a host volume and four ports.
- One bucket, one SeaweedFS role and one Vault key fewer.

### What becomes harder

- An outage of OpenObserve now loses spans, because no second store holds
  them.
- A script that read traces from Tempo's query API on ubuntu:3200 must use
  OpenObserve's search API, which needs a login.

### Risks we accept

- No soak compared both stores day by day, so a span OpenObserve dropped
  before the removal goes unnoticed.
- The `tempo` bucket is emptied for good before the apply that drops it.
  Its traces were kept for 30 days and are also in OpenObserve.

## Revisit when

- OpenObserve cannot hold the trace volume within its memory or free tier
  (ADR 0045).
- A service needs a trace feature OpenObserve lacks.
