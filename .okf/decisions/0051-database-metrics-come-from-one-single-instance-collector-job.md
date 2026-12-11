---
type: decision
title: "ADR 0051: Database metrics come from one single-instance collector job"
description: "A single OpenTelemetry Collector service job scrapes firebat's Postgres for OpenObserve, instead of a firebat-only receiver inside the otel-hostmetrics system job."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T09:15:15Z
status: stable
sources:
  - resource: "deployments/applications/services/otel-postgres.hcl"
  - resource: "deployments/applications/services/otel-postgres/config.yaml"
  - resource: "deployments/applications/services.tf"
related:
  - /decisions/0049-host-metrics-come-from-an-opentelemetry-collector-job.md
  - /decisions/0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md
  - /decisions/0044-a-credential-minted-outside-terraform-goes-into-a-kv-path-the-earlier-root-writes-as-a-placeholder.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:23Z
---

# ADR 0051: Database metrics come from one single-instance collector job

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

OpenObserve's Infra > Databases Metrics tab reads `postgresql_*` metrics and
query samples in the `_o2_dbm_server` stream. Only a database receiver makes
them. Alloy v1.19.2 has no postgresql receiver, so the OpenTelemetry Collector
contrib image must run it (spike:openobserve-databases-metrics/2). ADR 0049
put that image in `otel-hostmetrics`, a system job on every node, and said
other host signals should go there. A database is not a host signal, and there
is one Postgres, on firebat, whose CPU is fully reserved.

### Who this affects

The operator, who applies both roots and reads the Databases page, and anyone
who adds another database to OpenObserve.

## Decision

Database metrics come from `otel-postgres`, one service job with count 1 in
the applications root, beside the Postgres role it logs in as. It runs the
contrib image otel-hostmetrics pins, with only the postgresql receiver. Its
config is a YAML file in git, loaded with `file()`, and its secrets arrive as
env from Vault. We rejected a receiver inside `otel-hostmetrics` limited to
firebat, because a system job would need per-node config, would put the
database login in the infrastructure root before the role exists, and would
add load to firebat, which has no CPU to spare. We rejected Prometheus's
`postgres-exporter`, because OpenObserve's page reads OpenTelemetry names.

- A database receiver **MUST** run in a single-allocation service job, not in
  a system job.
- Its collector config **MUST** be a native YAML file in git with no secret in
  it; secrets **MUST** reach it as env rendered from Vault into `secrets/`.
- It **MUST** log in as a role with `pg_monitor` and nothing else.
- It **MUST** enable only the metrics and events the page reads (ADR 0048),
  and **MUST** run `memory_limiter` first under a hard memory limit.
- A second database **SHOULD** be a second receiver in the same job, not a
  second job.

## Consequences

### What becomes easier

- The job can run on any node with room, away from firebat.
- The role, its KV entries, the token copy and the job sit in one root, so one
  apply creates them in order.
- The config file is checked by the collector's own `validate` and by a test
  that parses it as YAML.

### What becomes harder

- The cluster runs three collectors: Alloy, `otel-hostmetrics` and
  `otel-postgres`, each with its own config shape.
- The YAML's `${env:...}` references must be escaped before Nomad parses the
  jobspec as HCL2, which `services.tf` does with `replace()`.
- The placement is pinned by hand, so a busy node means a manual move.

### Risks we accept

- When the job's node is down, the Metrics tab goes empty. Nothing reschedules
  it elsewhere.
- Query samples hold normalized statements, so OpenObserve stores table and
  column names.

## Revisit when

- Alloy ships a postgresql receiver, so one agent could do all of it.
- A second database server joins the cluster, or the page needs
  `pg_stat_statements`.
