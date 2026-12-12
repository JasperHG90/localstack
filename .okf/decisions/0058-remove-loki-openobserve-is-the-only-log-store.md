---
type: decision
title: "ADR 0058: Remove Loki: OpenObserve is the only log store"
description: "Loki is removed on the operator's word of 2026-12-11 and its 30 days of logs deleted; Alloy sends every log line to OpenObserve alone."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T18:16:44Z
status: stable
sources:
  - resource: "deployments/infrastructure/services/alloy.hcl"
  - resource: "deployments/applications/storage.tf"
related:
  - /decisions/0052-remove-grafana-without-a-soak-openobserve-is-the-only-dashboard-and-alert-ui.md
  - /decisions/0054-remove-tempo-without-a-soak-openobserve-is-the-only-trace-store.md
verified:
  - by: human:JasperHG90
    at: 2026-12-12T09:50:02Z
---

# ADR 0058: Remove Loki: OpenObserve is the only log store

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Since ticket `openobserve-logs`, Alloy wrote every journald and Nomad task
log line to both Loki and OpenObserve. ADR 0052 removed Grafana on
2026-12-11 and kept Loki, because the operator's order named only Grafana
and removing Loki deletes its bucket and 30 days of logs. With Grafana gone,
nothing in the cluster read Loki: a check of the repo, the Consul catalog,
the Nomad jobs and Loki's own query logs found no reader but one loop live
check (spike:loki-removal/5). On 2026-12-11 the operator asked "Can we
remove loki?" after being told this, and that the logs would be deleted.

### Who this affects

- The operator, who reads logs.
- Anyone who adds a service whose logs should be searchable.

## Decision

We removed Loki on 2026-12-11 and deleted its logs, about 1.3 GiB. Alloy
now sends every log line to OpenObserve alone. The job, its host volume,
bucket, SeaweedFS role, rollback key and firewall rules went with it.

Nothing read Loki, and OpenObserve held the same lines. Keeping it cost a
host volume and memory on ubuntu, a bucket on SeaweedFS and a second write
for every line on every node. We rejected keeping Loki as a cold fallback,
because a second log store nobody reads drifts unseen, as Tempo would have.
We rejected exporting the old logs into OpenObserve first: it already held
every line since `openobserve-logs`, and Loki kept only 30 days.

- A service **SHOULD** log JSON to stdout or stderr and let Alloy ship it.
- Alloy **MUST** send logs only to OpenObserve.
- A second log store **MUST NOT** be added without a new record.

## Consequences

### What becomes easier

- One place to read logs, beside traces and metrics.
- Alloy writes each line once.
- ubuntu frees a host volume and two ports, and SeaweedFS one bucket, role
  and key.

### What becomes harder

- An OpenObserve outage now loses log search, and lines Alloy cannot send
  within its retry window are lost.
- LogQL is gone. Log queries use OpenObserve's SQL.

### Risks we accept

- Loki's logs are deleted for good. OpenObserve's copy reaches back only to
  when its `nomad` and `journal` streams started.
- The reader check saw about 30 hours of Loki's query logs and could not
  list every Nomad job, so a rare reader outside the repo could break.

## Revisit when

- OpenObserve cannot hold the log volume within its memory or free tier
  (ADR 0045).
- A service needs a log feature OpenObserve lacks.
