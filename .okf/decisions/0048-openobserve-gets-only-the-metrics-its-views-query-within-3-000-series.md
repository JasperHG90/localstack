---
type: decision
title: "ADR 0048: OpenObserve gets only the metrics its views query, within 3,000 series"
description: "Prometheus sends OpenObserve only the metric names its dashboards and alerts query, within 3,000 live series, with shared names scoped and wide histograms thinned."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-09T20:29:02Z
status: stable
sources:
  - resource: "deployments/infrastructure/services/prometheus.hcl"
  - resource: "deployments/applications/openobserve/dashboards"
  - resource: "cli/tests/test_openobserve_dashboards.py"
related:
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
  - /decisions/0047-openobserve-gets-only-the-metrics-its-dashboards-chart.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:21Z
---

# ADR 0048: OpenObserve gets only the metrics its views query, within 3,000 series

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

ADR 0047 sent OpenObserve only the metric names its three dashboards chart,
1,476 live series. Nine more dashboards, and alerts after them, would bring
that to 4,828 series kept by name alone, mostly histogram buckets
(spike:openobserve-service-dashboards/1). Every Python service exports
`http_request_duration_seconds_bucket`, though only Embark's panels chart it,
and a rule on `__name__` alone cannot keep a name for one job.

### Who this affects

The operator, and anyone who adds an OpenObserve panel or alert that queries
Prometheus metrics.

## Decision

OpenObserve still gets only the metric names its views query, where a view
is any dashboard panel or alert rule that runs PromQL there. The whole set
stays within 3,000 live series, about 1.7 GB a day. A name every service
exports is kept for the one job a view charts, and a histogram over 300
series is thinned to seven `le` bounds. On 2026-12-09 this came to 78 names
and 2,033 series.

We rejected keeping whole names, 1,800 series over budget, and cutting
panels until it fit, which drops the latency questions. We rejected
recording rules that compute each p95 in Prometheus: they go when Prometheus
is replaced, and a panel could no longer group the buckets another way.

- Every name a view queries **MUST** be kept, and no other.
  `cli/tests/test_openobserve_dashboards.py` fails otherwise.
- The keep **MUST** be one `keep` rule over `[__name__, job]`, its regex a
  list of `(names);job` alternatives with `.*` for any job, because two keep
  rules both apply.
- A shared name **MUST** be scoped to the one job its views chart, and the
  views **SHOULD** filter on that job too.
- A histogram over 300 series **MUST** be thinned by one `drop` on
  `[__name__, le]` after the keep, keeping `+Inf` and the bound nearest each
  of 0.1, 0.5, 1, 2.5, 5 and 10 seconds.
- The builder **MUST** count the rule's live series in Prometheus before an
  apply that adds names, with the rule's own regexes, and **MUST NOT** apply
  a set over 3,000.
- ADR 0047's rules on case, lowercase panels and the ingest token still hold.

## Consequences

### What becomes easier

- An alert can query the same names a dashboard charts, with no second list.
- A review checks the series count against a fixed budget.

### What becomes harder

- A p95 read from thinned buckets is coarser between bounds: between 1 and
  2.5 seconds it interpolates over the whole gap.
- The drop lists the bounds it removes, since RE2 has no negative lookahead,
  so a new bound in an exporter passes through until someone adds it.

### Risks we accept

- The count is taken at one moment. A new label value, such as another
  Bifrost model, grows the set between counts.
- OpenObserve's memory with about 80 metric streams is measured only a day
  after the apply.

## Revisit when

- The live count passes 3,000, or OpenObserve's memory passes 900 MiB of its
  1024 MB limit.
- Prometheus is replaced, as `prometheus-to-victoriametrics` plans.

## Supersedes

- [ADR 0047](0047-openobserve-gets-only-the-metrics-its-dashboards-chart.md): its rule now covers alerts as well as dashboards, within a 3,000 live-series budget, with shared names scoped to one job and wide histograms thinned to seven le bounds.
