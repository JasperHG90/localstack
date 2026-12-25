---
type: spike
title: Spike openobserve-log-dashboards/4
description: at steady state with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under 1024m with the production env run the 13 Services and Cluster Overview log panels at once over 24 h without OOM, and does turning the memory cache off help?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:16:53+00:00'
slug: openobserve-log-dashboards
n: 4
outcome_written: true
---

# Spike openobserve-log-dashboards/4

at steady state with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under 1024m with the production env run the 13 Services and Cluster Overview log panels at once over 24 h without OOM, and does turning the memory cache off help?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-logdash-mem/r4_steady.py
```

## Outcome

**The risk is real (exit 1): at steady state the 24 h dashboard fits once, then a second load sits at 983 MiB of 1024, and a few more OOM-kill OpenObserve.** Local docker, invented data. 4,599,540 lines (2.76M nomad, 1.84M journal) were loaded under a 3g cap and the WAL was flushed to parquet. Then OpenObserve Enterprise v1.2.0 was recreated on the same volume with the production env under 1024m, 8 CPUs and a 60 lines/s trickle. Idle anon was **298 MiB**.
- The 13 Services and Cluster Overview log panels, all at once over 24 h: the first round peaked at **814 MiB anon**, every query 200, slowest 1.8 s. Anon did not come back down (747 MiB at the next start). The second round peaked at **983 MiB**, every query 200, slowest 5.1 s. A 6 h round then hit 927, and a 1 h round 823, but the 823 is only the level the earlier rounds had already reached. Two tabs over 24 h (26 queries) survived at 964 MiB, with queries up to 29 s.
- `ZO_MEMORY_CACHE_ENABLED=false` does not help: 877, then 976, then 904 at 6 h. Two tabs then **OOM-killed and restarted** OpenObserve (anon 1000 MiB).
- DataFusion logged at most 10 MB per query. The growth is outside its 384 MB pool, so `ZO_MEMORY_CACHE_DATAFUSION_MAX_SIZE` is not the knob. The rows each query read (scan_records) match the window: 2.76M at 24 h, 0.74M at 6 h, 0.14M at 1 h.
- Limits: local disk instead of S3 plus disk cache, an x86 host, no trace or metric ingest at the same time (production has less margin), and the queries went straight to the API. The UI may split a dashboard query into time partitions.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_steady.py`: a copy of `/tmp/claude-1000/spike-logdash-mem/r4_steady.py`, which the command used
