---
type: plan
title: 'Plan: openobserve-service-dashboards'
description: Rebuild the metric panels of nine remaining Grafana dashboards as curated OpenObserve dashboards kept in git, with the metrics they chart held to 3,000 live series in total.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:31:52+00:00'
slug: openobserve-service-dashboards
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-service-dashboards

Relayed from: none


## Intent

The operator is moving everything off Grafana to OpenObserve, and Grafana and
Loki go later in `grafana-loki-removal`. `openobserve-metrics-dashboards`
already rebuilt Cluster Overview, Nomad and SeaweedFS, and `tempo-to-openobserve`
rebuilt OpenViking's five trace panels (ADR 0046, ADR 0047 in
`.okf/decisions/`). This ticket rebuilds the metric panels of nine more
Grafana dashboards in `deployments/infrastructure/services/grafana/`:
`bifrost.json`, `embark.json`, `ingress.json`, `nats.json`,
`node-detail.json`, `openviking.json` (its metric panels; its trace panels
already moved), `postgres.json`, `retrieval-quality.json` and
`services.json`. Each becomes one OpenObserve v8 file of the same base name
in `deployments/applications/openobserve/dashboards/`, pushed by
`scripts/openobserve_push_dashboards.sh` on every apply. Grafana's copies
stay until `grafana-loki-removal`.

**Split (operator, 2026-12-09).** Log panels are not in this ticket. The
stub `openobserve-log-dashboards` adds the SQL log panels to these files and
rebuilds `logs.json` once `openobserve-logs` has created the log streams.
Each dashboard's description here names its Loki panels as coming from that
ticket. Alert metrics are out of scope: `openobserve-alerts` amends the
keep-list rule for the names its alerts need.

The operator asked for "the most important metrics for all services", not a
copy of every panel. Measured live on 2026-12-09: all Grafana dashboards
together query 148 metric names holding 6,146 series, about 3.5 GB/day at
0.57 GB/day per 1,000 series. The biggest are histogram buckets:
`http_request_duration_seconds_bucket` 1,296, `bifrost_upstream_latency_seconds_bucket`
1,144, `SeaweedFS_s3_request_seconds_bucket` 750 (already kept),
`bifrost_stream_first_token_latency_seconds_bucket` 255.

**Curation rule.** Per service, a panel stays when it answers one of five
questions: is it up (scrape `up` or a readiness gauge), how much traffic
(request rate), how many fail (error rate or ratio), how slow (p95 from one
histogram), how full (one or two saturation gauges: memory, connections,
queue depth, pending messages). A panel goes when it repeats another panel's
question (a quantiles chart beside a p95 stat), breaks a kept number down
only for deep debugging (vector funnel, body sizes, token throughput, lock
counts, tuple ops, swap, inodes, NIC errors), or charts something the cluster
cannot produce (replication lag on a single Postgres). Each dashboard's
description names every Grafana metrics panel it leaves out, in quotes, with
the reason, as the existing three do. Where a dropped panel used a metric no
kept panel uses, the metric leaves the keep list too: series cost is per
metric name, not per panel.

**Budget (operator, 2026-12-09).** OpenObserve receives at most 3,000 live
series in total: the existing 26 names (1,476 series, counted below) plus the new
ones. That is about 1.7 GB/day at most. The builder counts it against
Prometheus before the apply with the keep rule's own selectors and records
the count in the verdict.

**Keep rule (spike:openobserve-service-dashboards/1).** Counted live on
2026-12-09, the existing 26 names hold 1,476 series, not 1,365, and the
curated table adds 60 names. Keeping all 86 by name alone is 4,828 series.
The rule that fits, rule C, is 2,197:

- Keep by `__name__`, in Prometheus's case, as today.
- Scope `http_requests_total` and `http_request_duration_seconds_bucket` to
  `job="embark"` with a keep on `source_labels: [__name__, job]` (60 to 3
  and 1,296 to 42 series). Only Embark's panels chart them.
- Scope every `pg_*` name to one of its two scrape jobs, `postgres` and
  `postgres-exporter`, which both scrape the same server. That saves 166
  more, so about 2,030 in total.
- A `drop` on `source_labels: [__name__, le]` after the keep thins every
  histogram over 300 series to `+Inf` and the bound nearest each of 0.1,
  0.5, 1, 2.5, 5 and 10 s: `bifrost_upstream_latency_seconds_bucket` (1,144
  to 364) and the already-kept `SeaweedFS_s3_request_seconds_bucket` (750 to
  210; its powers-of-two bounds kept are 0.1024, 0.4096, 0.8192, 3.2768,
  6.5536 and 13.1072). The existing SeaweedFS p95 panel then reads the
  thinned buckets.

The keep-list test's parser learns the `[__name__, job]` keep and the
`[__name__, le]` drop. It still holds the lowercased kept name set equal to
the names the dashboards chart.

**Starting curation** (metric panels only; the builder trims further if the
count says so):

| Dashboard | Kept | Left out |
|---|---|---|
| Bifrost | request rate, success ratio, error rate, active requests, upstream p95; request, error and p95 by provider; provider key health; request rate by model; tokens by model 24h | quantiles chart, active by method, p95 by model, token throughput, both streaming panels, cost (no live series) |
| Embark | up, request rate, error ratio, p95, cache hit ratio, coalesced share; rate by route, response codes, p95 by route; memory and OOM | quantiles chart, high-resolution histogram, body sizes, the three decision breakdowns, cache hit timeseries |
| Ingress | HAProxy up, req/s, active sessions, 5xx rate, backends down, responses by class, 5xx per backend, backend status; Consul up | frontend sessions, bytes in/out, KV ops, RPC rate, service nodes by status; catalog services, raft peers, failing checks (no live series) |
| NATS | up, connections, slow consumers, messages/s, consumer pending, JetStream streams (messages, bytes) | subscriptions, uptime, bytes/s, connections over time, memory/CPU, redelivered, first/last seq, consumer count |
| Node Detail | per node: up, load 1m, CPU cores, total memory, CPU by mode, disk usage by mountpoint, disk I/O bytes, network traffic | uptime, load 5/15, memory breakdown, swap, inodes, I/O await, NIC errors and drops |
| OpenViking | scrape up, service, storage, retrieval backend and model provider readiness; HTTP rate by route and status, in-flight; queue depth | retrieval rate, zero-result ratio, retrieval p95, embedding errors (no live series); results per retrieval, rerank fallback, by-context-type panels, quantiles chart, vector funnel and selectivity, model call rate and p95, tokens, cache by level, operations, stages, tasks, locks, memory actions, dropped series |
| PostgreSQL | pg_up, connections used, cache hit ratio, deadlocks, connections by state, transactions/s, database size, long-running queries | uptime, tuple ops, block I/O, replication lag, conflicts |
| Retrieval Quality | the six last-run stats; embedding recall against 14-day average; does reranking earn its place; rerank on a fixed pool; run outcomes | which half moved, vector geometry, live retrieval (on the OpenViking dashboard), stage timings, canary sets |
| Services | health summary, hermes and redis memory RSS | none of its metric panels |

The panels keep their Grafana titles so the twin-or-reason test can match
them.

**Rules carried from the earlier ticket** (`.okf/components/openobserve.md`):
every panel writes metric names in lowercase while the keep list stays in
Prometheus's case. Every curated name must have live series in Prometheus
before it is charted (the Nomad dashboards named metrics Nomad never emits),
and a panel with none is dropped with its reason, or rebuilt on a live
metric that answers the same question, named in the description. A `{__name__=~"..."}`
selector is rewritten as a sum of named metrics, so the keep-list test sees
each name. Template variables are left out, as in the earlier three: Node
Detail, Ingress, NATS and PostgreSQL chart every node, proxy, stream or
database instead.

**Curated names with no live series** (spike:openobserve-service-dashboards/1),
handled under that rule:

- `bifrost_cost_total`: Bifrost's "Cost (24h)" stat and the cost column of
  "Cost & tokens by model (24h)" are dropped; the table keeps its token
  columns.
- `consul_catalog_services`, `consul_raft_peers`,
  `consul_health_node_status`: Ingress's "Catalog services", "Raft peers"
  and "Failing checks" are dropped; "Consul up" stays on `up`.
- `openviking_retrieval_requests_total`,
  `openviking_retrieval_zero_result_total`,
  `openviking_retrieval_latency_seconds_bucket`,
  `openviking_embedding_errors_total`: OpenViking's "Retrieval rate (5m)",
  "Zero-result ratio (1h)", "Retrieval p95 (5m)" and "Embedding errors by
  code (5m)" are dropped. Traffic and errors come from the kept "HTTP rate
  by route and status (5m)" panel.
- `nomad_client_allocs_restart`, `nomad_client_allocs_oom_killed`: already
  in the keep list as event-only metrics, which Nomad emits only once a
  restart or OOM kill happens (`openobserve-metrics-dashboards`). The
  Services health summary and Embark's memory and OOM panel keep them, and
  their descriptions say they stay empty until then.

**Bifrost key health (operator, 2026-12-09).** Grafana's panel filters out
`__BIFROST_UNMONITORED_KEYS__`, which the infrastructure root fills in from
git-ignored tfvars so key names stay out of the public repo. The OpenObserve
file keeps the same placeholder. A new `bifrost_unmonitored_keys` variable
in `deployments/applications/variables.tf`, set in the git-ignored
`private:deployments/applications/vars/prod.tfvars` and shown in
`deployments/applications/vars/prod.tfvars.example`, reaches
`terraform_data.openobserve_dashboards` as an environment variable, and the
push script substitutes it into each file before comparing and pushing. The
value never reaches a command line or the repo.

**Memory, measured after apply.** OpenObserve's memory under about 60 more
metric streams cannot be measured before this ticket and `openobserve-logs`
both land, so it is a check, not a risk. A day after the applications apply
the builder records OpenObserve's memory from Nomad allocation stats. Past
900 MiB of its 1024 MB limit, the builder trims the keep list first, then
raises the limit within orangepi4a's unreserved memory (about 680 MB) in
`deployments/applications/services/openobserve.hcl`.

**Decision record.** ADR 0047 is accepted and is never rewritten. This
ticket changes its rule: OpenObserve still gets only the names its views
query, now within a 3,000 live-series budget, with a shared name scoped to
one job and wide histograms thinned to seven `le` buckets. So the builder
writes one draft record that supersedes 0047 (kmctl's `supersede` tool), and
words its rule to cover every OpenObserve view that queries Prometheus
metrics, dashboards and alerts alike. `openobserve-alerts`, which depends on
this ticket, then extends that same draft (or, once it is accepted, cites it)
instead of writing a second superseding record. 0047 itself gets no edit
beyond what `supersede` writes.

**Keep-rule mechanics.** Two `keep` rules in a row both apply, and
Prometheus's RE2 regex cannot exclude a name, so the job-scoped keep is
written as one rule over `[__name__, job]` whose regex lists every kept
name, with `.*` for the job of names kept from any job and the one job for
the scoped names. The count before the apply runs that exact regex over
name and job.

The outcome that shows it worked: after the applications apply, the nine
dashboards in OpenObserve's folder `lab` show the last 24 hours, every kept
metric panel draws data, the keep list counts at most 3,000 live series in
Prometheus, and OpenObserve stays under 900 MiB a day later.

## Problems

- P1: Nine Grafana dashboards' metric panels exist only in Grafana, so retiring Grafana loses every service's health view
- P2: Rebuilding every metric panel as written would add about 4,800 series to OpenObserve, because most are histogram buckets and the keep rule cannot scope a shared metric name to one job
- P3: Bifrost's key-health panel needs a value from git-ignored tfvars that only the infrastructure root has, and the push script sends files unchanged

## Goals

- G1: The operator reads each service's up, traffic, errors, latency and saturation in OpenObserve from dashboards kept in git
- G2: OpenObserve receives at most 3,000 live series in total, counted before the apply

## Outcomes

### O1: Prometheus's keep rule sends the curated metric names within 3,000 series, scoped to one job where a name is shared
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/infrastructure/services/prometheus.hcl`, `cli/tests/test_openobserve_dashboards.py`, `cli/tests/test_openobserve.py`, `.okf/components/openobserve.md`, `.okf/decisions/0047-openobserve-gets-only-the-metrics-its-dashboards-chart.md`, `deployments/applications/services/openobserve.hcl`
- checked by: a draft decision record superseding 0047 whose rule covers dashboards and alerts, present and passing `kmctl check`; the keep-list test still holding the lowercased kept names equal to the charted names, with the `[__name__, job]` keep (embark's two HTTP names, `pg_*` on one job) and the `[__name__, le]` drop on the Bifrost and SeaweedFS buckets parsed and `+Inf` kept; before apply, a live Prometheus count over the keep rule's selectors at or under 3,000 (spike:openobserve-service-dashboards/1 counted 2,197 before the `pg_*` scoping), recorded in the verdict; a day after apply, OpenObserve's memory under 900 MiB
- seen by: nobody

### O2: The push script fills in Bifrost's unmonitored keys from an applications variable
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `scripts/openobserve_push_dashboards.sh`, `deployments/applications/variables.tf`, `deployments/applications/services.tf`, `deployments/applications/vars/prod.tfvars.example`, `cli/tests/test_openobserve_dashboards.py`
- checked by: a push-script test against the fake API that a file holding `__BIFROST_UNMONITORED_KEYS__` is stored with the value from the environment, that an unchanged file still gets no PUT, and that the value is on no command line
- seen by: nobody

### O3: Nine service dashboards exist in OpenObserve with the curated PromQL panels
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1, O2
- touches: `new:deployments/applications/openobserve/dashboards/bifrost.json`, `new:deployments/applications/openobserve/dashboards/embark.json`, `new:deployments/applications/openobserve/dashboards/ingress.json`, `new:deployments/applications/openobserve/dashboards/nats.json`, `new:deployments/applications/openobserve/dashboards/node-detail.json`, `new:deployments/applications/openobserve/dashboards/openviking.json`, `new:deployments/applications/openobserve/dashboards/postgres.json`, `new:deployments/applications/openobserve/dashboards/retrieval-quality.json`, `new:deployments/applications/openobserve/dashboards/services.json`, `cli/tests/test_openobserve_dashboards.py`, `docs/reference/monitoring.md`
- checked by: the metrics-dashboard tests extended to the nine files (v8, PromQL panels on `stream_type: "metrics"`, lowercase names, a twin or a quoted reason for every Grafana metrics panel, tables one row per series, no panel charting a name the builder found without live series except the two event-only Nomad names); after apply, every kept metric panel drawing data for the last 24 hours
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve v1.2.0's PromQL cannot run PromQL these nine dashboards use and the earlier three did not: `clamp_min`, `or vector(0)`, `topk`, `time() - x`, `increase(...[24h])`, `avg_over_time(...[14d])`, a comparison filter such as `haproxy_backend_status == 0`, and `histogram_quantile` over a bucket set thinned by an `le` drop rule. If several core panels cannot be expressed, the dashboards lose the questions the curation rule exists to answer. Settled by spike:openobserve-service-dashboards/4: all 16 constructs matched Prometheus v3.2.1 within 1%, on the instant query and a 15-minute range, through the production keep and `le` drop shape (largest difference 8e-16). spike:openobserve-service-dashboards/2 parsed and ran every construct; its range mismatches came from Prometheus losing samples on a full disk, which spike 4 confirmed. Limit: synthetic data, one 15-minute run plus a 14-day backfill. Names must still be queried in lowercase.
- R2: The curated set does not fit 3,000 live series in total even with job scoping and thinned buckets. Then the budget or the curation rule must change, which is the operator's call. Settled by spike:openobserve-service-dashboards/1 against live Prometheus on 2026-12-09: keep by name alone is 4,828; with `job="embark"` scoping it is 3,517; with the `le` thinning on Bifrost's and SeaweedFS's buckets (rule C) it is 2,197, about 800 under. Scoping `pg_*` to one scrape job saves 166 more. Limit: an instant count at one moment, so the builder counts again before the apply.
