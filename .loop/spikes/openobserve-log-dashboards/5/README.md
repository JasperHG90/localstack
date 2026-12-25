---
type: spike
title: Spike openobserve-log-dashboards/5
description: 'which setting keeps the Services and Cluster Overview log panels under 900 MiB in a 1024m OpenObserve v1.2.0 with one day of logs, over three repeated opens: a 1 h or 6 h dashboard range, ZO_QUERY_THREAD_NUM=2, or ZO_FEATURE_QUERY_QUEUE_ENABLED=true at 24 h?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:40:10+00:00'
slug: openobserve-log-dashboards
n: 5
outcome_written: true
---

# Spike openobserve-log-dashboards/5

which setting keeps the Services and Cluster Overview log panels under 900 MiB in a 1024m OpenObserve v1.2.0 with one day of logs, over three repeated opens: a 1 h or 6 h dashboard range, ZO_QUERY_THREAD_NUM=2, or ZO_FEATURE_QUERY_QUEUE_ENABLED=true at 24 h?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logdash-mem/r5_mitigate.py
```

## Outcome

**Only a 1 h dashboard range held (exit 0 on that config alone). 6 h and both 24 h settings went over 900 MiB.** Same load as spike 4 (4,599,540 invented lines, WAL flushed, 60 lines/s trickle). Each config got a fresh 1024m OpenObserve Enterprise v1.2.0 with the production env (idle anon 300 to 316 MiB) and ran the 13 Services and Cluster Overview log panels at once, three times in a row, then as two tabs (26 queries).
- **1 h, production env: anon peaks of 468, 528 and 583 MiB, 678 with two tabs. Every query 200, slowest 0.36 s.** It still climbs about 55 MiB per open, and the run did not show where that stops.
- 6 h: 757, 889, then **948** (fail), and 960 with two tabs. Slowest query 1.1 s, no OOM.
- 24 h with `ZO_QUERY_THREAD_NUM=2`: 972 MiB on the first open. No help (DataFusion `target_partitions` was already 2).
- 24 h with `ZO_FEATURE_QUERY_QUEUE_ENABLED=true`: 917 MiB on the first open, then **an OOM restart** on the second. On the third, every query hung about 589 s, the same stall spike 3 saw after a restart.
- Settles the mitigation question: no ZO_* setting tried makes 24 h fit, and a 1 h default range is the only one with margin. Limits as spike 4: local disk instead of S3, x86, no trace or metric load at the same time, queries sent straight to the API.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r5_mitigate.py`: a copy of `/tmp/claude-1000/spike-logdash-mem/r5_mitigate.py`, which the command used
