---
type: spike
title: Spike openobserve-metrics-dashboards/2
description: does OpenObserve Enterprise v1.2.0 answer PromQL for remote-written metric names with capital letters (node_memory_MemTotal_bytes, SeaweedFS_*) as the Grafana dashboards write them, or only under a lowercased name?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:52:09+00:00'
slug: openobserve-metrics-dashboards
n: 2
outcome_written: true
---

# Spike openobserve-metrics-dashboards/2

does OpenObserve Enterprise v1.2.0 answer PromQL for remote-written metric names with capital letters (node_memory_MemTotal_bytes, SeaweedFS_*) as the Grafana dashboards write them, or only under a lowercased name?

The command exited 1:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_case.py
```

## Outcome

**R2 is real for metric names with capital letters (exit 1).** OpenObserve Enterprise v1.2.0 lowercases the stream name on remote_write: `node_memory_MemTotal_bytes` is stored as `node_memory_memtotal_bytes`, and invented `SeaweedFS_*` textfile metrics as `seaweedfs_volumeserver_volumes` and `seaweedfs_s3_request_total`. PromQL does not lowercase the name in a query. All 5 exprs written as the dashboards write them (node_memory_Mem*, `sum(SeaweedFS_volumeServer_volumes)`, `rate(SeaweedFS_s3_request_total…)`, `SeaweedFS_s3_bucket_size_bytes`) returned 200 with 0 series. The same exprs with lowercase names returned data, and so did a binary op and `rate`. `{__name__="node_memory_MemTotal_bytes"}` returned empty, and a `__name__=~"(?i)…"` regex got 400 "metric name is required".
So every SeaweedFS panel (13 exprs) and the 2 memory panels must lowercase their metric names when rebuilt. Label names and values keep their case. One ingest of about 2 minutes, local docker on arm64. The script's check against Prometheus's own copy used the wrong port, so ignore its 401 line.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_case.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_case.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/common.py`, which the command used
