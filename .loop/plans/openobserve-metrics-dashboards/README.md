---
type: plan
title: 'Plan: openobserve-metrics-dashboards'
description: Copy the samples the OpenObserve dashboards use from Prometheus into OpenObserve with remote_write and an ingest-only token, and rebuild the Cluster Overview, Nomad and SeaweedFS Grafana dashboards as OpenObserve dashboards kept in git.
slug: openobserve-metrics-dashboards
epic: null
depends_on: [tempo-to-openobserve]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:29:44+00:00'
---

# openobserve-metrics-dashboards

Relayed from: none

## Intent

OpenObserve holds traces only. Metrics stay in Prometheus 3.2.1
(`deployments/infrastructure/services/prometheus.hcl`), and every dashboard
that reads them is in Grafana. The operator wants metrics in OpenObserve and
the first dashboards rebuilt there, with Prometheus kept for now and replaced
later (the stub `prometheus-to-victoriametrics` stays open until then).

1. **Metrics in, only what the dashboards chart.** Prometheus keeps
   scraping and adds a `remote_write` to OpenObserve's Prometheus write
   endpoint on orangepi4a, with Basic auth using an org ingestion token that
   may only ingest. A `write_relabel_configs` keep rule sends only the metric
   names the OpenObserve dashboards query. Measured live on 2026-12-09:
   Prometheus holds 25,270 series under 2,188 metric names at 805 samples/s
   in 211 MiB. OpenObserve stores each metric name as its own stream at about
   199 bytes per sample (spike:openobserve-metrics-dashboards/1), so copying
   everything would be about 14 GB/day and, at about 150 MiB per 600 streams,
   would likely push OpenObserve past its 1024 MB Nomad limit and take trace
   ingest down with it. The dashboards' 27 metric names hold 1,365 live
   series, about 0.8 GB/day. The keep list is written in Prometheus's own
   case (`SeaweedFS_*`, `node_memory_MemTotal_bytes`), because the keep rule
   runs in Prometheus before OpenObserve lowercases the name; the dashboards
   query the lowercased names. O2's test compares the two sets lowercased and
   fails on a name in one but not the other, so a new panel cannot chart a
   metric that never arrives. The token follows the
   Alloy pattern exactly: the infrastructure root writes a placeholder at
   `default/prometheus/openobserve` in
   `deployments/infrastructure/secrets.tf` (Prometheus's job already reads
   `default/prometheus/*`), and the applications root mints a token named
   `prometheus` with `scripts/openobserve_mint_ingest_token.sh` from a second
   `terraform_data` in `deployments/applications/secrets.tf`. OpenObserve's
   firewall rule admits ubuntu on 5080 already for Alloy; the builder
   confirms it. While OpenObserve is down, remote_write queues and retries
   and scraping goes on (spike:openobserve-metrics-dashboards/3). While the
   placeholder token stands, OpenObserve answers 401 and Prometheus drops
   those batches; that lasts until the first applications apply mints the
   token.
2. **Dashboards.** Cluster Overview, Nomad and SeaweedFS
   (`deployments/infrastructure/services/grafana/cluster-overview.json`,
   `nomad.json`, `seaweedfs.json`) are rebuilt as OpenObserve dashboards with
   PromQL panels, as files in the folder `tempo-to-openobserve` creates,
   pushed by its push script (`openobserve_push_dashboards.sh`) on every apply.
   Cluster Overview's two Loki panels are left out: logs are not in
   OpenObserve. A query OpenObserve's PromQL cannot run is rewritten or the
   panel is dropped. OpenObserve lowercases metric names on ingest, so every
   panel writes them in lowercase, and the dashboard's description says which. Grafana's
   copies stay.
3. **The Nomad panels name metrics Nomad does not emit.** Live Prometheus
   (2026-12-09) has no series for most names the Grafana Nomad dashboard and
   Cluster Overview's allocation panel query. Nomad 1.x emits
   `nomad_client_allocations_{running,pending,blocked,migrating,terminal}`,
   not `nomad_client_allocs_{running,pending,failed,terminal}`;
   `nomad_client_allocs_cpu_total_percent` and `nomad_client_allocs_memory_rss`
   carry no `_value` suffix; the eval queue is
   `nomad_nomad_broker_total_waiting`. The `nomad_client_allocations_*` gauges
   count per node and carry no `exported_job` (live labels: node, host,
   node_class, node_pool, node_status, no job), so they are not a rename:
   allocation-count panels chart per node and per node class. Per-job running
   allocations come from the per-allocation metrics, which carry
   `exported_job`, `alloc_id`, `task_group` and `task`:
   `count by (exported_job) (count by (exported_job, alloc_id)
   (nomad_client_allocs_memory_rss))`, which returned 28 jobs live. That
   expression feeds Cluster Overview's Service health panel, and the Nomad
   dashboard's `exported_job` and `task_group` variables read
   `label_values(nomad_client_allocs_memory_rss, ...)`. Pending, failed and
   terminal allocations have no per-job source, so those panels show per-node
   totals and say so. `nomad_client_allocs_memory_cache`,
   `nomad_raft_leader_lastContact` and a failed-allocations gauge have no live
   series at all. This ticket fixes the names in both Grafana's
   `nomad.json` and `cluster-overview.json` and the OpenObserve rebuilds, drops
   the panels with no emitted metric (each dashboard's description names them
   and why), and keeps `nomad_client_allocs_restart` and
   `nomad_client_allocs_oom_killed` panels, which Nomad emits only when the
   event happens, with a description saying they are empty until then.

The outcome that shows it worked: the three dashboards in OpenObserve show
the last 24 hours with the same shape as their Grafana twins, from samples
that arrived through remote_write, and the `prometheus` token gets 401 on a
PromQL query.

## Problems

- P1: Metrics exist only in Prometheus, so OpenObserve cannot chart them and Prometheus cannot be replaced by it later
- P2: The Cluster Overview, Nomad and SeaweedFS dashboards exist only in Grafana
- P3: Grafana's Nomad dashboard and Cluster Overview's allocation panel query metric names Nomad does not emit, so those panels are empty today

## Goals

- G1: Every sample of the metrics the OpenObserve dashboards chart reaches OpenObserve, through a credential that can only ingest
- G2: The operator reads cluster, Nomad and SeaweedFS health in OpenObserve from dashboards kept in git
- G3: Every Nomad panel in Grafana charts a metric Nomad emits, or is gone with its reason stated

## Outcomes

### O1: Prometheus remote-writes the dashboards' metrics to OpenObserve with an ingest-only token
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/prometheus.hcl`, `deployments/applications/services/openobserve.hcl`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services.tf`, `deployments/applications/secrets.tf`, `cli/tests/test_openobserve.py`
- checked by: tests that the Prometheus config carries the remote_write with the token from Vault and a `write_relabel_configs` keep rule on `__name__` written in Prometheus's case, and that the applications root mints a `prometheus` token; after apply, `up` and `node_*` series queryable through OpenObserve's PromQL as root, and the token getting 401 on that query
- seen by: operator

### O2: Cluster Overview, Nomad and SeaweedFS exist as OpenObserve dashboards pushed from git
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:deployments/applications/openobserve/dashboards/cluster-overview.json`, `new:deployments/applications/openobserve/dashboards/nomad.json`, `new:deployments/applications/openobserve/dashboards/seaweedfs.json`, `test_openobserve_dashboards.py`
- checked by: tests that each dashboard JSON parses, carries one PromQL panel per Grafana metrics panel it replaces or names the dropped panel and why in its description, writes metric names in lowercase, and that the lowercased keep list in `prometheus.hcl` equals the lowercased metric names the dashboards query; after apply, every panel drawing data for the last 24 hours in OpenObserve except the event-only restart and OOM panels
- seen by: operator

### O3: Grafana's Nomad panels query the metric names Nomad emits
- kind: behaviour
- goal: G3
- fixes: P3
- needs: none
- touches: `deployments/infrastructure/services/grafana/nomad.json`, `deployments/infrastructure/services/grafana/cluster-overview.json`, `cli/tests/test_grafana_openobserve_links.py`
- checked by: a test that no Grafana panel or template variable queries `nomad_client_allocs_{running,pending,failed,terminal}`, a `_value`-suffixed alloc metric, `nomad_nomad_eval_waiting` or `nomad_raft_leader_lastContact`, that no selector on `nomad_client_allocations_*` filters on `exported_job`, and that the template variables read `nomad_client_allocs_memory_rss`; after the infrastructure apply, Cluster Overview's Service health panel and the Nomad dashboard's allocation, CPU, memory and eval-queue panels drawing data in Grafana
- seen by: operator

## Could invalidate this plan

- R1: Prometheus v3.2.1 remote_write cannot deliver to OpenObserve Enterprise v1.2.0 with an org ingestion token, or that token can also query metrics. Then the ingest-only credential pattern fails and metrics need a user with a role. Settled by spike:openobserve-metrics-dashboards/1: remote_write with the token as basic_auth password landed 85,726 samples with 0 failed; the token got 401 on PromQL query, query_range, series, label values, search and stream list; a 120 s outage queued and backfilled with no Prometheus restart. Confirmed by spike:openobserve-metrics-dashboards/3 (exit 0, 13/13 checks).
- R3: The Nomad allocation panels cannot be rebuilt per job because the per-node gauges carry no job label. Settled by spike:openobserve-metrics-dashboards/5 against live Prometheus on 2026-12-09: per-job running counts come from `count by (exported_job, alloc_id)` over `nomad_client_allocs_memory_rss`; pending, failed and terminal stay per node.
- R2: OpenObserve's PromQL cannot run most of the queries in the three dashboards, or the cluster's sample rate puts ingest near the 50 GB/day free tier or OpenObserve past orangepi4a's memory. Then the dashboards cannot be rebuilt faithfully, or metrics cannot go to OpenObserve at all. Partly real, absorbed: spike:openobserve-metrics-dashboards/1 ran all 36 PromQL exprs with no parse or function error, and spike:openobserve-metrics-dashboards/2 showed OpenObserve lowercases metric names on ingest while PromQL does not, so the rebuilt panels MUST write metric names in lowercase (`node_memory_memtotal_bytes`, `seaweedfs_*`, `nomad_raft_leader_lastcontact`); label names and values keep their case. With names lowercased, spike:openobserve-metrics-dashboards/4 ran all 36 exprs from the three dashboards, with invented `SeaweedFS_*` and `nomad_*` samples, and every one returned data with the same series count as Prometheus (exit 0). Load: about 0.57 GB/day per 1000 series at 30 s and 199 B per stored sample; OpenObserve grew about 150 MiB with 595 streams from 1752 series. Live, all of Prometheus is 25,270 series and 2,188 metric names, too much for OpenObserve's 1024 MB limit, so the plan sends only the dashboards' 27 metric names, 1,365 live series (measured 2026-12-09 on ubuntu's Prometheus), about 0.8 GB/day and under 1% of the free tier; that is fewer series and streams than spike 1 ran at 587 MiB. The builder records OpenObserve's memory a day after the apply; if it passes 900 MiB of the 1024 MB limit, it raises the limit within orangepi4a's free memory (about 680 MB unreserved) in `deployments/applications/services/openobserve.hcl`. Retention is OpenObserve's 30 days, about 25 GB in SeaweedFS at this rate.
