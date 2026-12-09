---
type: spike
title: Spike openobserve-service-dashboards/4
description: with a gap-free Prometheus reference, does OpenObserve Enterprise v1.2.0 PromQL match Prometheus v3.2.1 within 1% (instant and range) for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:12:29+00:00'
slug: openobserve-service-dashboards
n: 4
outcome_written: true
---

# Spike openobserve-service-dashboards/4

with a gap-free Prometheus reference, does OpenObserve Enterprise v1.2.0 PromQL match Prometheus v3.2.1 within 1% (instant and range) for clamp_min, or vector(0), topk, time() - x, increase[24h], avg_over_time[14d], == 0 filters and histogram_quantile over le-thinned buckets?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-dash-r1/spike_r1.py
```

## Outcome

**Exit 0: 16/16 constructs match within 1% on the instant query at T and on a 15-minute range; the largest difference was 8e-16.** Same setup as spike 2 (local docker on arm64, Prometheus v3.2.1 scraping an invented exporter every 30s for 932s and remote-writing with the production keep/drop shape, OpenObserve Enterprise v1.2.0), now with enough disk.
- Reference was whole this time: Prometheus counted 31 scrapes in 20 minutes, and the raw dumps held 31 samples per series on both sides with no value differences. The "only in prom / only in o2" lists in stdout are the same samples, offset by under a second (OpenObserve truncates to whole seconds).
- Matched: clamp_min (gauge and ratio), `or vector(0)` (left absent and present), error ratio by provider, topk, `time() - x`, increase[24h] (by provider and total), avg_over_time[14d] (live and backfilled), count_over_time[14d], `== 0` and `count(== 0) or vector(0)`, histogram_quantile over thinned buckets (by provider and overall).
- This confirms spike 2's range mismatches came from the gaps in Prometheus's data, not from OpenObserve. It settles risk R1 for these constructs.
- Limits: one 15-minute run on synthetic data; the `[24h]` and `[14d]` windows covered 15 minutes of live data plus a backfill. Streams are still stored lowercased, so dashboards must query lowercase names. The remote-storage counters printed empty (a script query issue), which does not affect the result.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/spike-dash-r1/spike_r1.py`, which the command used
- `files/exporter.py`: a copy of `/tmp/claude-1000/spike-dash-r1/exporter.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-dash-r1/common.py`, which the command used
