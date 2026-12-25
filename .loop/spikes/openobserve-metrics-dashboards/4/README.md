---
type: spike
title: Spike openobserve-metrics-dashboards/4
description: with metric names lowercased, do all PromQL exprs in the cluster-overview, nomad and seaweedfs Grafana dashboards run on OpenObserve Enterprise v1.2.0 query_range and return data wherever the metric exists, including node_memory_*, SeaweedFS_* and nomad_* names with capitals?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:10:56+00:00'
slug: openobserve-metrics-dashboards
n: 4
outcome_written: true
---

# Spike openobserve-metrics-dashboards/4

with metric names lowercased, do all PromQL exprs in the cluster-overview, nomad and seaweedfs Grafana dashboards run on OpenObserve Enterprise v1.2.0 query_range and return data wherever the metric exists, including node_memory_*, SeaweedFS_* and nomad_* names with capitals?

The command exited 0:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r2.py
```

## Outcome

**R2 as revised does not hold (36/36 ok-data, exit 0).** The script read every non-Loki expr from the cluster-overview, nomad and seaweedfs dashboards at HEAD (36 unique). It set `$exported_job`, `$task_group` and `$node_class` to `.*` and lowercased the metric names only. Each expr then ran on OpenObserve Enterprise v1.2.0 query_range as root.
- Data: Prometheus v3.2.1 remote-wrote node-exporter metrics plus invented `SeaweedFS_*` and `nomad_*` samples (including `nomad_raft_leader_lastContact`) for 21 metric families, from the textfile collector. Counters grew every 15s. The exporter was also scraped as jobs `nomad` and `seaweedfs`. Ingest lasted about 4 minutes.
- Result: 36 ok-data, 0 ok-empty-absent, 0 error. On every expr OpenObserve returned the same series count as Prometheus did for the as-written expr. Both `node_memory_mem*` panels returned data. So did `histogram_quantile`, `increase[6h]`, `topk`, `or vector(0)`, unary minus and vector/vector division.
- Streams were stored lowercased (`seaweedfs_volumeserver_volumes`, `nomad_raft_leader_lastcontact`), so the rebuilt panels must use lowercase metric names. This settles R2's query half. Load and memory were not re-measured here (see spike 1). The metric names were invented to match the dashboards, not taken from the live cluster.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r2.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r2.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/common.py`, which the command used
