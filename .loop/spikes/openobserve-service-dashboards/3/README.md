---
type: spike
title: Spike openobserve-service-dashboards/3
description: does OpenObserve Enterprise v1.2.0 PromQL match Prometheus v3.2.1 on instant and range queries for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 and thinned histogram_quantile, and do both hold the same raw samples?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:22:11+00:00'
slug: openobserve-service-dashboards
n: 3
outcome_written: true
---

# Spike openobserve-service-dashboards/3

does OpenObserve Enterprise v1.2.0 PromQL match Prometheus v3.2.1 on instant and range queries for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 and thinned histogram_quantile, and do both hold the same raw samples?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-dash-r1/spike_r1.py
```

## Outcome

**Exit 1, setup failure: this run says nothing about R1.** A dead `spkd-prom` container and the `spkd-net` network were left over from an unrecorded local run in which Prometheus exited with code 2 (not OOM-killed) partway through the queries. `docker network create` refused. The leftovers were removed by hand and the script now force-disconnects on cleanup. See spike 4.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/spike-dash-r1/spike_r1.py`, which the command used
- `files/exporter.py`: a copy of `/tmp/claude-1000/spike-dash-r1/exporter.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-dash-r1/common.py`, which the command used
