---
type: decision
title: "ADR 0049: Host metrics come from an OpenTelemetry Collector job"
description: "A system job runs the OpenTelemetry Collector contrib image with only the hostmetrics receiver for OpenObserve's Hosts page, not Alloy."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-09T20:45:38Z
status: stable
sources:
  - resource: "deployments/infrastructure/services/otel-hostmetrics.hcl"
  - resource: "cli/tests/test_otel_hostmetrics.py"
related:
  - /decisions/0044-a-credential-minted-outside-terraform-goes-into-a-kv-path-the-earlier-root-writes-as-a-placeholder.md
  - /decisions/0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:22Z
---

# ADR 0049: Host metrics come from an OpenTelemetry Collector job

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

OpenObserve's Infra > Hosts page said "No host telemetry visible". The page
reads OpenTelemetry hostmetrics names (`system_*`) with the resource
attributes `host.name` and `os.type` (spike:openobserve-infra-views/2).
Alloy, already on every node, cannot make them: v1.19.2 has no
`otelcol.receiver.hostmetrics` at any stability level
(spike:openobserve-infra-views/1). Its `prometheus.exporter.unix` gives
`node_*` names the page does not read, about 275 streams of them
(spike:openobserve-infra-views/3). Alloy's separate `alloy otel` engine has a
hostmetrics receiver, but the CLI marks it experimental. The operator chose a
separate job on 2026-12-09.

### Who this affects

The operator, who reads the Hosts page and runs the cluster. Anyone who adds a
system job, because this one takes a hard 128 MB on every node. Anyone who
rotates Alloy's OpenObserve token, because this job uses it too.

## Decision

Host metrics for OpenObserve come from `otel-hostmetrics`, a Nomad system job
that runs the OpenTelemetry Collector contrib image with only the hostmetrics
receiver. It is the upstream build of the receiver the page was written for,
so the names and attributes match without a translation layer. Alloy's
`node_*` route was rejected because the page does not read those names and it
costs about 45 times the streams. The `alloy otel` engine was rejected because it is
experimental and would put log and trace shipping on every node behind it.

- The job **MUST** enable only the metrics the Hosts page reads, each set
  explicitly, so OpenObserve holds one stream per metric and no more.
- The job **MUST** set a hard memory limit with `GOMEMLIMIT` below it and a
  `memory_limiter` first in the pipeline.
- The image **MUST** be pinned by index digest alone.
- The job **MUST** send with an ingest-only token copied into its own KV path,
  following [ADR 0044](/decisions/0044-a-credential-minted-outside-terraform-goes-into-a-kv-path-the-earlier-root-writes-as-a-placeholder.md),
  never a user login.
- Other host signals **SHOULD** go to this collector before a third agent is
  added.

## Consequences

### What becomes easier

- The Hosts page fills from six streams, against 275 for the `node_*` route.
- Upgrading the collector is a digest bump, apart from Alloy's release cycle.
- A broken collector stops only host metrics. Logs and traces keep shipping.

### What becomes harder

- Every node runs two agents. The collector's 128 MB adds to Alloy's 128,
  and ubuntu kept 8 MB unallocated after it on 2026-12-09
  (spike:openobserve-infra-views/10).
- Rotating Alloy's token means renaming it in two `terraform_data` blocks.

### Risks we accept

- The spikes ran under docker on amd64, not podman or arm64. A restart loop or
  wrong host view shows only after the apply.
- A new metric on the Hosts page in a later OpenObserve release stays empty
  until someone enables it here.

## Revisit when

- Alloy ships a stable hostmetrics receiver, so one agent can do both jobs.
- A node runs out of memory for a second system job.
- OpenObserve's Hosts page changes the metrics it reads.
