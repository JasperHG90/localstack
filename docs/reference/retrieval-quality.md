---
description: The dashboards that cover retrieval, the traces panels, and the alerts that fire when OpenViking's retrieval goes wrong.
stale_after: 2027-01-19
sources:
  - resource: deployments/applications/openobserve/dashboards/embark.json
  - resource: deployments/applications/openobserve/dashboards/openviking.json
  - resource: deployments/applications/openobserve/dashboards/openviking-traces.json
  - resource: deployments/applications/openobserve/alerts/retrieval-quality.json
---

# Retrieval quality

Retrieval fails quietly: every request returns 200 while the answers get worse.
Two OpenObserve dashboards, in the `lab` folder, and three alerts show part of
that. Nothing on the cluster scores the embedding and rerank models
themselves, so a model that got worse shows up nowhere.

| Dashboard | Answers |
|---|---|
| Embark | Are the two models serving, and how fast? |
| OpenViking | Is live retrieval finding and ranking things? |

## Alerts

They are in `deployments/applications/openobserve/alerts/retrieval-quality.json`.

| Alert | Fires when |
|---|---|
| `OpenVikingRerankFallback` | OpenViking asked for a rerank and served results in vector order instead |
| `OpenVikingNoCandidates` | vector search returns less than one candidate per retrieval |
| `OpenVikingZeroResults` | empty retrievals rise well above their own last fortnight |

An empty result is often right, because nobody saved anything that answers the
question, so the last alert watches the change and not the level.

## Where the numbers come from

| Service | Job label | Route |
|---|---|---|
| embark | `embark` | `:8000/metrics`, unguarded, found through the Consul `prometheus` tag |
| OpenViking | `openviking` | `:1933/metrics`, its one route with no auth dependency |

embark's cache, coalescing and auth counters carry an `embark_` prefix. Its
HTTP series come from prometheus-fastapi-instrumentator and carry the
library's `http_` names, so every query for them has to filter on
`job="embark"`.

Per-request cache counts and batch sizes are not in Prometheus at all. embark
sets them as `embark.*` attributes on the request span, so they are in
OpenObserve, reachable from any log line through the trace id.

## The panels that read from traces

The "OpenViking traces" dashboard is not Prometheus. ov-postgres and the
ov-ext retrieval wrapper emit spans, and its panels run SQL over them in
OpenObserve's `default` traces stream.

It earns its place by doing the one thing a counter cannot: aggregating a span
attribute's value. The average of `ov_retrieval_keyword_hits` is how many URIs
the keyword leg contributed, a number that exists nowhere else.

The `outcome` attribute is the other half. Prometheus can show the funnel
collapsing. Only the span says the pass declined to run and why.
`backend_lacks_similarity` means ov-postgres is too old to offer
`pairwise_similarity`, so hybrid retrieval quietly ranks without its diversity
pass and every other signal stays green.

The dashboard opens on the last 24 hours. Traces are kept 30 days, as are
Prometheus's metrics.

## See also

- [How to respond to a retrieval-quality alert](../how-to/respond-to-a-retrieval-quality-alert.md)
  for what to do when one of these alerts fires.
- [Monitoring stack](monitoring.md) for the stack itself.
