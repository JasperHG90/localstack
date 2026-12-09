---
type: spike
title: Spike openobserve-logs/2
description: does OpenObserve Enterprise v1.2.0 under a 1024m limit stay under 800 MiB while taking ~1 GB/day of log lines (53 lines/s) into nomad and journal streams via _json with an o2oi_ token, plus a small trace/metric load, for 15 min, and how much disk per GB ingested?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:09:10+00:00'
slug: openobserve-logs
n: 2
outcome_written: true
---

# Spike openobserve-logs/2

does OpenObserve Enterprise v1.2.0 under a 1024m limit stay under 800 MiB while taking ~1 GB/day of log lines (53 lines/s) into nomad and journal streams via _json with an o2oi_ token, plus a small trace/metric load, for 15 min, and how much disk per GB ingested?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r23/r2_steady.py
```

## Outcome

**The memory half of R2 does not hold (exit 0).** OpenObserve Enterprise v1.2.0 ran in local docker on arm64 with `--memory 1024m --memory-swap 1024m`, OpenFGA and the production ZO_* env. It took 47,117 invented lines in 901 s of real time (52.3 lines/s, 1.01 GB/day of message bytes, 1.67 GB/day of JSON with label columns) into `nomad` and `journal` via `_json` with an o2oi_ token. A small OTLP load ran alongside: 5 spans/s and 100 gauge points every 15 s. All 1,778 batches got 200 with failed 0.
- docker stats: 286 to 369 MiB, median 315 MiB from t=300 s on. The process's VmRSS peaked at 415 MiB and its VmHWM (the highest RSS it ever reached) was 427 MiB, against 409 MiB idle. Ingest at this rate adds about 20 MiB.
- Disk per GB is **not measured**. The WAL was not written out as parquet within 13 min of the end, so the stream stats stayed at 0 and /data/stream was never created. /data/wal held 6.6 MiB for 10.6 MB of messages, but that is only a rough guide.
- Limits: local disk instead of the SeaweedFS bucket, telemetry off, no query load, 15 min only. Alloy's own 256 MB limit on the smallest node (the second half of R2) was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_steady.py`: a copy of `/tmp/claude-1000/spike-logs-r23/r2_steady.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r23/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r23/common.py`, which the command used
