---
type: spike
title: Spike openobserve-metrics-dashboards/3
description: does Prometheus v3.2.1 remote_write deliver to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token as basic_auth password, does that token get 401 on PromQL query/query_range/series/label values, and does Prometheus survive a 120 s OpenObserve outage without restart and backfill?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:10:46+00:00'
slug: openobserve-metrics-dashboards
n: 3
outcome_written: true
---

# Spike openobserve-metrics-dashboards/3

does Prometheus v3.2.1 remote_write deliver to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token as basic_auth password, does that token get 401 on PromQL query/query_range/series/label values, and does Prometheus survive a 120 s OpenObserve outage without restart and backfill?

The command exited 0:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r1.py
```

## Outcome

**R1 does not hold (13/13 checks, exit 0).** Ran in local docker on arm64: OpenObserve Enterprise v1.2.0 with OpenFGA v1.23.0, Prometheus v3.2.1 and node-exporter v1.8.2, scraping every 15s.
- Root minted an o2oi_ ingestion token. remote_write to `/api/default/prometheus/api/v1/write`, with the token as the basic_auth `password_file`, sent 8,605 samples in 90s with 0 failed, and root's PromQL query returned `up`.
- The token got 401 on PromQL query, query_range, series and label values.
- With OpenObserve stopped for 120s, Prometheus stayed ready with 0 restarts. Its send lag reached 113s, with 13k samples pending and 0 dropped. It caught up 10s after OpenObserve came back. `count_over_time` found 7 raw samples (out of about 8) scraped during the outage, so the outage window was backfilled.
- This settles R1 and repeats spike 1's R1 result. Not tested: outages longer than 2 minutes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/spike_r1.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/common.py`, which the command used
