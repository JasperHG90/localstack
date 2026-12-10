---
type: spike
title: Spike openobserve-databases-view/4
description: under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:14:21+00:00'
slug: openobserve-databases-view
n: 4
outcome_written: true
---

# Spike openobserve-databases-view/4

under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-combined/combined_1536.py
```

## Outcome

**Exit 0, but by only 19 MiB: peak anon 1361 against the 1380 bar.** This is spike 3 with the read check fixed. One day of invented logs (4,599,540 lines, WAL flushed) in a fresh production-env container under 1536m (8 CPUs, 60 lines/s trickle). Idle anon 190 MiB. The 4.5 h trace backfill (102,928 spans) peaked at 294. Then live spans ran (7,186 db at 4.1/s, 3,945 bg) with 116 24 h `/databases` and `/queries` reads per endpoint, all 200. Anon peaked at 527 before rollup 1 (live+781 s, 40 rows).
- Peak anon per step (anon at step start): open 1 **967** (658), open 2 **968** (415), open 3 **1023** (751), two tabs **1299** (605). After rollup 2 (live+1688 s, 36 rows), two tabs again peaked at **1361** (590). Anon between steps was 411-654. Every log query returned 200, the slowest in 3.5 s. No OOM kill, no restart. memory.current reached 1536, which is page cache the kernel can reclaim.
- Against logs alone (spike:openobserve-logs/9: two tabs 1237), the Databases load adds about 60-125 MiB to the two-tab peak. Spike 3, the same load, peaked at 1261 on the same step, so runs differ by about 100 MiB. That is five times the 19 MiB margin.
- R3 passes its test: nothing failed, and there was no OOM. The headroom is too thin to call safe, though: one unlucky run, or a third tab, could cross 1380. Limits: two runs, local disk not S3, x86, invented data, and another OpenObserve spike sharing the host at the time.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/combined_1536.py`: a copy of `/tmp/claude-1000/spike-combined/combined_1536.py`, which the command used
