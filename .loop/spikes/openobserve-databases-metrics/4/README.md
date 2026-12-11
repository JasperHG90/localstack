---
type: spike
title: Spike openobserve-databases-metrics/4
description: with the postgresql receiver at collection_interval 60s (query samples and the five metrics every 60 s) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:14:26+00:00'
slug: openobserve-databases-metrics
n: 4
outcome_written: true
---

# Spike openobserve-databases-metrics/4

with the postgresql receiver at collection_interval 60s (query samples and the five metrics every 60 s) plus one day of logs, psycopg spans at 4.1/s, the rollup and 24 h Databases + Metrics tab reads, does OpenObserve Enterprise v1.2.0 under a hard 1536m limit stay under 1380 MiB anon with no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_60s.py
```

## Outcome

**Exit 1: 60 s collection still misses the 1380 bar by 15 MiB. Peak anon 1395, no OOM kill, no restart.** This is spike:openobserve-databases-metrics/3 with one change: the receiver's `collection_interval` is 60s, and the day of backfill matches it. That means 57,200 sample rows (40 per 60 s poll) and 47,190 metric points at 60 s. The harness, the Metrics tab reads every 30 s, and the steps are the same. No other OpenObserve containers were running on the host this time.
- Peak anon per step, with spike 3 (10 s collection) in brackets: open 1 **1328** (1417), open 2 1164 (1063), open 3 1103 (1194), two tabs plus Metrics **1344** (1444), the same after rollup 2 **1395** (1442). Before rollup 1, live load peaked at 1038 (1247). Idle was 270 (258).
- Only the last step failed. Its start anon (713) was in line with the other steps, so the overshoot came from that one 26-query burst plus Metrics reads. Every read returned 200: 118 Metrics tab reads and 114 Databases reads per endpoint. Database load returned 97-100 points, and live firebat samples landed. The collector ran at 48 of its 128 MiB.
- Moving to 60 s cuts four of the five peaks by 50-100 MiB, but not enough: the worst step is still over 1380. The steps also move by about 100 MiB from run to run, and open 2 went *up*, so most of the peak is the log-dashboard burst, not the receiver data.
- R4 is not settled: the plan with 60 s collection still crosses the bar on the hardest step, though with no OOM. Limits: one run, arm64, local disk, invented data, and the 40 backends per poll is a guess.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_dbm_60s.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4/r4_dbm_60s.py`, which the command used
