---
type: spike
title: Spike openobserve-service-dashboards/2
description: does OpenObserve Enterprise v1.2.0 PromQL return the same results as Prometheus v3.2.1 for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:03:01+00:00'
slug: openobserve-service-dashboards
n: 2
outcome_written: false
---

# Spike openobserve-service-dashboards/2

does OpenObserve Enterprise v1.2.0 PromQL return the same results as Prometheus v3.2.1 for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-dash-r1/spike_r1.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/spike-dash-r1/spike_r1.py`, which the command used
- `files/exporter.py`: a copy of `/tmp/claude-1000/spike-dash-r1/exporter.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-dash-r1/common.py`, which the command used
