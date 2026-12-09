---
type: spike
title: Spike openobserve-service-dashboards/2
description: does OpenObserve Enterprise v1.2.0 PromQL return the same results as Prometheus v3.2.1 for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:22:06+00:00'
slug: openobserve-service-dashboards
n: 2
outcome_written: true
---

# Spike openobserve-service-dashboards/2

does OpenObserve Enterprise v1.2.0 PromQL return the same results as Prometheus v3.2.1 for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-dash-r1/spike_r1.py
```

## Outcome

**Exit 1: 9/16 matched. Every construct parses and runs on OpenObserve Enterprise v1.2.0, and every instant query at T matched Prometheus v3.2.1 except one.** Local docker on arm64: Prometheus scraped an invented exporter every 30s for 946s and remote-wrote with the production shape: keep on `__name__` in Prometheus's case, drop on `[__name__, le]`, metadata off, o2oi_ token. A 14-day gauge was backfilled into both sides (OpenObserve took it only with `ZO_INGEST_ALLOWED_UPTO=400`).
- Matched within 1% on instant and 15-minute range queries: clamp_min in a ratio, `or vector(0)` with the left side absent, the error ratio by provider, `== 0` and `count(== 0) or vector(0)`, avg_over_time and count_over_time `[14d]` on the backfill, and histogram_quantile over thinned buckets (le `+Inf, 0.1, 0.5, 1.0, 5.0` kept, by provider and overall).
- Instant matched, range differed (13-53%): clamp_min on a gauge, `or vector(0)` with the left side present, topk, `time() - x`, increase[24h]. The live avg_over_time[14d] differed on both, by 11%.
- A 6-minute dry run matched 16/16, so the gap appears with more data. Spike 4 looks for missing samples. Streams were lowercased, and querying the mixed-case name returns 0 series.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/spike-dash-r1/spike_r1.py`, which the command used
- `files/exporter.py`: a copy of `/tmp/claude-1000/spike-dash-r1/exporter.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-dash-r1/common.py`, which the command used
