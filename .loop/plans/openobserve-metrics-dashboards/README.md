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
   series, about 0.8 GB/day. A test keeps the keep list equal to the metric
   names the dashboard files use, so a new panel cannot chart a metric that
   never arrives. The token follows the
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

The outcome that shows it worked: the three dashboards in OpenObserve show
the last 24 hours with the same shape as their Grafana twins, from samples
that arrived through remote_write, and the `prometheus` token gets 401 on a
PromQL query.

## Problems

- P1: Metrics exist only in Prometheus, so OpenObserve cannot chart them and Prometheus cannot be replaced by it later
- P2: The Cluster Overview, Nomad and SeaweedFS dashboards exist only in Grafana

## Goals

- G1: Every sample of the metrics the OpenObserve dashboards chart reaches OpenObserve, through a credential that can only ingest
- G2: The operator reads cluster, Nomad and SeaweedFS health in OpenObserve from dashboards kept in git

## Outcomes

### O1: Prometheus remote-writes the dashboards' metrics to OpenObserve with an ingest-only token
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/prometheus.hcl`, `deployments/applications/services/openobserve.hcl`, `deployments/infrastructure/secrets.tf`, `deployments/infrastructure/services.tf`, `deployments/applications/secrets.tf`, `cli/tests/test_openobserve.py`
- checked by: tests that the Prometheus config carries the remote_write with the token from Vault and a keep list equal to the metric names in the dashboard files, and that the applications root mints a `prometheus` token; after apply, `up` and `node_*` series queryable through OpenObserve's PromQL as root, and the token getting 401 on that query
- seen by: operator

### O2: Cluster Overview, Nomad and SeaweedFS exist as OpenObserve dashboards pushed from git
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:deployments/applications/openobserve/dashboards/cluster-overview.json`, `new:deployments/applications/openobserve/dashboards/nomad.json`, `new:deployments/applications/openobserve/dashboards/seaweedfs.json`, `test_openobserve_dashboards.py`
- checked by: tests that each dashboard JSON parses and carries one PromQL panel per Grafana metrics panel it replaces, or a reason in its description; after apply, every panel drawing data for the last 24 hours in OpenObserve
- seen by: operator

## Could invalidate this plan

- R1: Prometheus v3.2.1 remote_write cannot deliver to OpenObserve Enterprise v1.2.0 with an org ingestion token, or that token can also query metrics. Then the ingest-only credential pattern fails and metrics need a user with a role. Settled by spike:openobserve-metrics-dashboards/1: remote_write with the token as basic_auth password landed 85,726 samples with 0 failed; the token got 401 on PromQL query, query_range, series, label values, search and stream list; a 120 s outage queued and backfilled with no Prometheus restart. Confirmed by spike:openobserve-metrics-dashboards/3 (exit 0, 13/13 checks).
- R2: OpenObserve's PromQL cannot run most of the queries in the three dashboards, or the cluster's sample rate puts ingest near the 50 GB/day free tier or OpenObserve past orangepi4a's memory. Then the dashboards cannot be rebuilt faithfully, or metrics cannot go to OpenObserve at all. Partly real, absorbed: spike:openobserve-metrics-dashboards/1 ran all 36 PromQL exprs with no parse or function error, and spike:openobserve-metrics-dashboards/2 showed OpenObserve lowercases metric names on ingest while PromQL does not, so the rebuilt panels MUST write metric names in lowercase (`node_memory_memtotal_bytes`, `seaweedfs_*`, `nomad_raft_leader_lastcontact`); label names and values keep their case. With names lowercased, spike:openobserve-metrics-dashboards/4 ran all 36 exprs from the three dashboards, with invented `SeaweedFS_*` and `nomad_*` samples, and every one returned data with the same series count as Prometheus (exit 0). Load: about 0.57 GB/day per 1000 series at 30 s and 199 B per stored sample; OpenObserve grew about 150 MiB with 595 streams from 1752 series. Live, all of Prometheus is 25,270 series and 2,188 metric names, too much for OpenObserve's 1024 MB limit, so the plan sends only the dashboards' 27 metric names, 1,365 live series (measured 2026-12-09 on ubuntu's Prometheus), about 0.8 GB/day and under 1% of the free tier; that is fewer series and streams than spike 1 ran at 587 MiB. The builder records OpenObserve's memory a day after the apply; if it passes 900 MiB of the 1024 MB limit, it raises the limit within orangepi4a's free memory (about 680 MB unreserved) in `deployments/applications/services/openobserve.hcl`. Retention is OpenObserve's 30 days, about 25 GB in SeaweedFS at this rate.
