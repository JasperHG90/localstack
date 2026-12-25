---
type: spike
title: Spike openobserve-metrics-dashboards/1
description: does Prometheus v3.2.1 remote_write land metrics in OpenObserve Enterprise v1.2.0 with an ingest-only o2oi_ token (401 on PromQL query and search), survive an OpenObserve outage, and can OpenObserve's PromQL run every query in the cluster-overview, nomad and seaweedfs Grafana dashboards?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:52:06+00:00'
slug: openobserve-metrics-dashboards
n: 1
outcome_written: true
---

# Spike openobserve-metrics-dashboards/1

does Prometheus v3.2.1 remote_write land metrics in OpenObserve Enterprise v1.2.0 with an ingest-only o2oi_ token (401 on PromQL query and search), survive an OpenObserve outage, and can OpenObserve's PromQL run every query in the cluster-overview, nomad and seaweedfs Grafana dashboards?

The command exited 2:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_metrics.py
```

## Outcome

**R1 does not hold (15/15 checks). R2 holds in part (exit 2 = R2 only, 37/39).** Local docker on arm64: OpenObserve Enterprise v1.2.0 with OpenFGA v1.23.0, Prometheus v3.2.1 scraping itself and node-exporter v1.8.2 every 30s, 1752 series, 58.4 samples/s, about 10 minutes.
- **R1:** root minted token `prometheus` (o2oi_) through POST /api/default/ingestion-tokens. remote_write to `/api/default/prometheus/api/v1/write` with basic_auth (any username, token as `password_file`) sent 85,726 samples with 0 failed. 595 metric streams appeared, and root's PromQL query returned `up`. The token got 401 on PromQL query, query_range, series, label values, SQL `_search` and stream list. With OpenObserve stopped for 120s, Prometheus stayed ready with 0 restarts. Its queue lag grew to 120s (peak 6.3k samples pending, 0 dropped). It caught up 30s after OpenObserve returned, and the outage window was backfilled. Outages longer than 2 minutes were not tested.
- **R2:** the 36 unique PromQL exprs ran with no parse or function errors. 7 returned data, including `or vector(0)`, `count by`, `== 1` filters, `rate[1m]` and `rate[5m]`, and vector/vector division. 29 returned 200 and empty: the 27 nomad_*/SeaweedFS_* exprs (absent locally) and **2 node_memory_Mem* panels whose metrics were present**. Spike 2 traces this to metric names with capital letters. Label values and series APIs answer 200. 5 LogQL exprs (`{job="nomad"}`) are Loki queries and were not run.
- **Load:** OpenObserve stored about 199 B per sample (5.53 MB original for 29,184 records). Prometheus sent 7.3 B per sample over the wire. That is about 1.0 GB/day for this 1752-series stack, or about 0.57 GB/day per 1000 series at 30s. 50 GB/day is reached near 87k active series. Live cluster load was **not measured**: 192.168.2.47:9090 refuses this host, SSH has no key, and `nomad alloc exec` was denied. OpenObserve memory grew from 439 MiB idle to 587 MiB after ingest and queries.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_metrics.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_metrics.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/common.py`, which the command used
- `files/exprs.json`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/exprs.json`, which the command used
