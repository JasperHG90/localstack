---
type: decision
title: "ADR 0047: OpenObserve gets only the metrics its dashboards chart"
description: "Prometheus keeps scraping and remote-writes to OpenObserve only the metric names its dashboards query, through an ingest-only token, instead of every series."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-09T15:18:42Z
status: deprecated
sources:
  - resource: "deployments/infrastructure/services/prometheus.hcl"
  - resource: "deployments/applications/openobserve/dashboards"
  - resource: "cli/tests/test_openobserve_dashboards.py"
related:
  - /decisions/0044-a-credential-minted-outside-terraform-goes-into-a-kv-path-the-earlier-root-writes-as-a-placeholder.md
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
verified:
  - by: human:JasperHG90
    at: 2026-12-09T16:02:22Z
---

# ADR 0047: OpenObserve gets only the metrics its dashboards chart

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

The operator wants metrics in OpenObserve, so Prometheus can be replaced
later, and the Cluster Overview, Nomad and SeaweedFS dashboards rebuilt
there. Prometheus held 25,270 series under 2,188 metric names on 2026-12-09.
OpenObserve stores each metric name as its own stream, at about 199 bytes a
sample (spike:openobserve-metrics-dashboards/1). Copying everything would be
about 14 GB a day and, at about 150 MiB per 600 streams, would likely push
OpenObserve past its 1024 MB limit on orangepi4a, taking trace ingest down
with it. OpenObserve also lowercases metric names on ingest, and PromQL does
not (spike:openobserve-metrics-dashboards/2).

### Who this affects

The operator, who reads the dashboards and applies both roots, and anyone
who adds a panel to an OpenObserve dashboard.

## Decision

Prometheus keeps scraping and adds one `remote_write` to OpenObserve. A
`write_relabel_configs` keep rule on `__name__` sends only the metric names
the OpenObserve dashboards query: 26 names, about 1,400 series and under
1 GB a day. This keeps OpenObserve's memory and the free tier's 50 GB a day
far off while the dashboards get every sample they need.

We rejected copying every series, for the load above. We rejected a second
scraper, such as Alloy or an OpenObserve collector, because it would scrape
every target twice and duplicate Prometheus's config. We rejected a user
with a role for the write, because an org ingestion token can only ingest.

- The keep list **MUST** equal the lowercased metric names the OpenObserve
  dashboards query. `cli/tests/test_openobserve_dashboards.py` fails
  otherwise.
- The keep list **MUST** spell names in Prometheus's case, because the rule
  runs before OpenObserve lowercases them.
- OpenObserve panels **MUST** write metric names in lowercase.
- Prometheus **MUST** authenticate with an ingestion token from Vault at
  `default/prometheus/openobserve`, minted as ADR 0044 describes, and
  **MUST NOT** hold a user that can query.

## Consequences

### What becomes easier

- The operator reads cluster, Nomad and SeaweedFS health in OpenObserve
  beside the traces.
- Ingest grows only when a panel needs it, and a review sees each new name.

### What becomes harder

- A new OpenObserve panel needs its metric added to the keep list in the
  infrastructure root, and its data starts only from that apply.
- Ad hoc PromQL in OpenObserve sees only the kept names. Anything else is in
  Prometheus or Grafana.
- Prometheus now depends on OpenObserve for this copy. While OpenObserve is
  down, remote_write queues and retries, and scraping goes on
  (spike:openobserve-metrics-dashboards/3).

### Risks we accept

- Until the first applications apply mints the token, OpenObserve answers
  401 and Prometheus drops those batches.
- A long OpenObserve outage loses samples once Prometheus's queue gives up.
- OpenObserve's memory with metrics is measured only after the apply.

## Revisit when

- Prometheus is replaced, as `prometheus-to-victoriametrics` plans.
- OpenObserve's memory a day after the apply passes 900 MiB of its 1024 MB
  limit.
- Ad hoc queries in OpenObserve need names no dashboard charts.

## Corrections

- 2026-12-09: superseded by [ADR 0048](0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md).
