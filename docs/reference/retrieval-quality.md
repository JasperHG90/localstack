---
description: The three retrieval dashboards, the driftwatch canary metrics they read, and the alerts that compare each run against the last fortnight.
stale_after: 2027-01-19
sources:
  - resource: deployments/applications/services/driftwatch.hcl
  - resource: deployments/applications/services/driftwatch/goldset.jsonl
  - resource: deployments/applications/services/driftwatch/rerank-goldset.jsonl
  - resource: deployments/applications/openobserve/dashboards/retrieval-quality.json
  - resource: deployments/applications/openobserve/dashboards/openviking.json
  - resource: deployments/applications/openobserve/dashboards/openviking-traces.json
  - resource: deployments/applications/openobserve/alerts/retrieval-quality.json
---

# Retrieval quality

Retrieval fails quietly. When an embedding model is swapped, requantized, or
loses a preprocessing step, every request still returns 200, every latency
panel stays flat, and the answers get worse. Three OpenObserve dashboards, in
the `lab` folder, and one small service exist to make that failure loud.

| Dashboard | Answers |
|---|---|
| Embark | Are the two models serving, and how fast? |
| OpenViking | Is live retrieval finding and ranking things? |
| Retrieval Quality | Are the models still as good as they were? |

The first two read metrics the services already published. The third reads a
service built for it, `driftwatch`, which runs a fixed canary set through both
models once a day.

## The three failures worth naming

**The model changed.** New weights, a new quantization, a new prefix. The
vectors already in Postgres were written by the old model, so the store is now
mixing two embedding spaces and comparing them with cosine as though it were
not. `driftwatch_reference_cosine_mean` is what notices.

**The preprocessing changed.** A dropped normalization, a truncation, a
tokenizer that moved. Cosine cannot see any of these, because it divides
magnitude out. `driftwatch_embedding_norm_stddev` is what notices.

**The reranker stopped helping.** OpenViking asks embark to reorder a
shortlist. When that call fails, OpenViking serves the results in vector order
and reports no error at all. `openviking_retrieval_rerank_fallback_total` is
what notices, and `driftwatch_recall{stage="rerank"}` is what notices when the
reranker answers but answers badly.

## Reading the canary

driftwatch embeds 30 questions and the 60 documents that answer them, ranks
each question against the whole corpus, then hands the top 10 to the reranker
and looks at where the answer ended up. It then scores the reranker a second
time, on its own, against ten candidates fixed per query in a separate gold
set.

That second pass exists because the first cannot attribute a regression. A
reranker measured only on what the embedder shortlisted moves when the
*embedder* moves. The fixed pool is the same ten documents every run, so
`rerank` falling while `embedding` holds is the reranker, and the reverse is
the embedder. Each pool also carries the hard negative embark hand-authored
for that query: the adjacent, plausible, wrong answer a cross-encoder exists
to reject, which a corpus of other rows' answers does not supply.

- `driftwatch_recall{stage="embedding", k="10"}` is the headline: how often
  vector search alone puts the answer in its top 10.
- `driftwatch_recall{stage="pipeline", k="1"}` next to
  `driftwatch_recall{stage="embedding", k="1"}` says whether the cross-encoder
  earns its latency. The pipeline line below the embedding line means it is
  demoting right answers.
- `driftwatch_recall{stage="rerank", k="1"}` is the reranker on a pool the
  embedder never touched. It is the only number on the page that moves for the
  reranker and nothing else.
- `driftwatch_reference_cosine_mean` is today's vectors against the vectors
  recorded when the baseline was seeded.

Every alert on these compares today against the last fortnight rather than
against a fixed floor. Sixty documents of embark's own docs is not a
benchmark, so the absolute number means little. The change is what counts.

`pending_period_sec: 93600` (26 hours) on the trend alerts is "two
consecutive runs" written in seconds, since the canary runs daily. The alerts
are in `deployments/applications/openobserve/alerts/retrieval-quality.json`.

## Where the numbers come from

| Service | Job label | Route |
|---|---|---|
| embark | `embark` | `:8000/metrics`, unguarded, found through the Consul `prometheus` tag |
| OpenViking | `openviking` | `:1933/metrics`, its one route with no auth dependency |
| driftwatch | `driftwatch` | `:8010/metrics`, found through the Consul `prometheus` tag |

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
- [The retrieval-quality canary](../explanation/retrieval-quality-canary.md)
  for why driftwatch dials embark directly and what a canary cannot tell you.
- [Monitoring stack](monitoring.md) for the stack itself, and
  `applications/driftwatch/README.md` for how the canary set
  is built and how the image is pushed.
