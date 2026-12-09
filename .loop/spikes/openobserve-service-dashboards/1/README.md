---
type: spike
title: Spike openobserve-service-dashboards/1
description: does the curated OpenObserve keep list (26 existing names plus the kept panels' names) fit 3,000 live Prometheus series, with job scoping on shared names and thinned le buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:37:15+00:00'
slug: openobserve-service-dashboards
n: 1
outcome_written: true
---

# Spike openobserve-service-dashboards/1

does the curated OpenObserve keep list (26 existing names plus the kept panels' names) fit 3,000 live Prometheus series, with job scoping on shared names and thinned le buckets?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-dash-r3/count.py
```

## Outcome

Ran against live Prometheus on 2026-12-09. The plan's kept panels add 60 names to the existing 26, 86 in all. The existing 26 now hold 1,476 series (not 1,365). Totals: **A** keep by name only: 4,828 (a single `{__name__=~...}` selector agrees). **B** A plus `job="embark"` on `http_requests_total` (60 to 3) and `http_request_duration_seconds_bucket` (1,296 to 42): 3,517, still over. **C** B plus an `le` thinning on every histogram still over 300 series (`+Inf` and the bound nearest each of 0.1, 0.5, 1, 2.5, 5, 10): **2,197, fits**. Seven buckets per series: `bifrost_upstream_latency_seconds_bucket` drops from 1,144 to 364 (22 le values, 52 series each), and `SeaweedFS_s3_request_seconds_bucket` from 750 to 210 (25 le values, powers of two, so the kept bounds are 0.1024, 0.4096, 0.8192, 3.2768, 6.5536, 13.1072).
Thinning Bifrost alone after B gives 2,737, which also fits.
So R3 is settled: rule C fits with about 800 to spare.
For the builder:
- 10 curated names have no live series now and fail the live-series rule: `nomad_client_allocs_restart`, `nomad_client_allocs_oom_killed`, `bifrost_cost_total`, `consul_catalog_services`, `consul_raft_peers`, `consul_health_node_status`, and openviking `retrieval_requests_total`, `retrieval_zero_result_total`, `retrieval_latency_seconds_bucket`, `embedding_errors_total`.
- Every `pg_*` name is scraped twice, by jobs `postgres` and `postgres-exporter`. Scoping them to one job saves 166 more.
Limits: instant counts at one moment. Names come from the Grafana PromQL of the panels the plan's table keeps.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/count.py`: a copy of `/tmp/claude-1000/spike-dash-r3/count.py`, which the command used
