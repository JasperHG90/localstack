---
type: spike
title: Spike openobserve-service-dashboards/2
description: does OpenObserve Enterprise v1.2.0 PromQL return the same results as Prometheus v3.2.1 for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:45:38+00:00'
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

**Exit 1: 9/16 matched. This settles syntax: every construct parses and runs on OpenObserve Enterprise v1.2.0. It does not settle that the values match, because the Prometheus reference was probably missing samples.** Local docker on arm64. Prometheus v3.2.1 scraped an invented exporter every 30s for 946s and remote-wrote with the production shape: keep on `__name__` in Prometheus's case, drop on `[__name__, le]`, metadata off, an o2oi_ token. A 14-day gauge was backfilled into both sides. OpenObserve took it only with `ZO_INGEST_ALLOWED_UPTO=400`.
- **Matched within 1%** on the instant query at T and on a 15-minute range: clamp_min in a ratio, `or vector(0)` with the left side absent, the error ratio by provider, `== 0` and `count(== 0) or vector(0)`, avg_over_time and count_over_time `[14d]` over the 14-day backfill, and histogram_quantile over thinned buckets (le `+Inf, 0.1, 0.5, 1.0, 5.0` kept), both by provider and overall.
- **Instant matched, range did not (13-53% off):** clamp_min on a gauge, `or vector(0)` with the left side present, topk, `time() - x`, increase[24h]. The live avg_over_time[14d] was 11% off on both query types. A 6-minute dry run had matched 16/16.
- **Probable cause, from an unrecorded rerun with raw-sample dumps** (log kept outside the repo): the shared Docker disk filled up. Prometheus logged `no space left on device` and later crashed with a Go fault. Over 20 minutes it held 24 of the 32 expected samples, missing one block of 9, while OpenObserve held all 32 with equal values. The range differences fall where Prometheus has gaps. OpenObserve timestamps differ from Prometheus's by less than a second.
- Streams were stored lowercased. Querying the mixed-case name returns 0 series.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/spike-dash-r1/spike_r1.py`, which the command used
- `files/exporter.py`: a copy of `/tmp/claude-1000/spike-dash-r1/exporter.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-dash-r1/common.py`, which the command used
