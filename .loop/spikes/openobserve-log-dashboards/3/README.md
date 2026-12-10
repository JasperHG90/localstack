---
type: spike
title: Spike openobserve-log-dashboards/3
description: with one day's log volume (4.6M lines, ~1 GB) in OpenObserve Enterprise v1.2.0 under a 1024m limit, do the Services and Cluster Overview log panel queries run all at once over 24 h without OOM, and what are peak memory and latency?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:06:29+00:00'
slug: openobserve-log-dashboards
n: 3
outcome_written: true
---

# Spike openobserve-log-dashboards/3

with one day's log volume (4.6M lines, ~1 GB) in OpenObserve Enterprise v1.2.0 under a 1024m limit, do the Services and Cluster Overview log panel queries run all at once over 24 h without OOM, and what are peak memory and latency?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-logdash-mem/r3_volume.py
```

## Outcome

**Exit 1, but the baseline was not production-like, so spike 4 supersedes this run for the verdict.** Local docker, invented data: 4,599,540 lines (2.76M nomad, 1.84M journal, 1.9 GB JSON) ingested into OpenObserve Enterprise v1.2.0 under 1024m (8 CPUs, production env on local disk, `ZO_INGEST_ALLOWED_UPTO=25`) in 113 s (about 40,000 lines/s, 750 times the real rate; anon peaked at 598 MiB, no OOM).
- After the burst, anon stayed at about 670 MiB and the WAL held 320 MiB that had not moved to parquet 23 minutes later. From there, opening the 13 Services and Cluster Overview log panels at once over 24 h **OOM-killed OpenObserve within 2.6 s** (anon 994 MiB, oom_kill 1, restart). After the restart (WAL replay), all 13 queries returned 200 but each took **about 590 s**, and anon peaked at 907 MiB. 6 h and 1 h rounds passed (anon 843 and 788 MiB, every query under 0.7 s). Two tabs at once over 24 h (26 queries) restarted it again.
- What it shows: a 1024m OpenObserve with a large unflushed WAL has no room for the dashboard. What it does not show: the steady state, where the WAL holds only the last minutes. DataFusion's own pool logged at most 12 MB per query. The cache settings it printed were `MEM max size 256.00 MB, Datafusion pool size: 384.00 MB`, derived from the 1 GB cgroup.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_volume.py`: a copy of `/tmp/claude-1000/spike-logdash-mem/r3_volume.py`, which the command used
