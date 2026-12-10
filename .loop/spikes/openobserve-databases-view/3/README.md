---
type: spike
title: Spike openobserve-databases-view/3
description: under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:40:27+00:00'
slug: openobserve-databases-view
n: 3
outcome_written: true
---

# Spike openobserve-databases-view/3

under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-combined/combined_1536.py
```

## Outcome

**Kept as a failed run: the script crashed in its summary (it appended each Databases read batch as a list), so it never checked the read statuses. The memory numbers are valid; spike:openobserve-databases-view/4 reran it with the fix.** One day of invented logs (4,599,540 lines, WAL flushed) in a fresh production-env container under 1536m, 60 lines/s trickle. Idle anon 191 MiB. The 4.5 h trace backfill (102,928 spans) peaked at 294. With live spans (4.1/s db, 2.3/s bg) and 24 h Databases reads every 30 s, anon peaked at 513 before rollup 1 (live+781 s, 39 rows). Then the 24 h log panel steps: open 1 peaked at 857, open 2 at 892, open 3 at 1028, two tabs at 1013 (anon between steps 367-626). After rollup 2 (live+1684 s), two tabs peaked at **1261**, the highest of the run and 119 MiB under 1380. Every log query returned 200. No OOM kill, no restart. memory.current reached 1536 (page cache, which the kernel can reclaim).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/combined_1536.py`: a copy of `/tmp/claude-1000/spike-combined/combined_1536.py`, which the command used
