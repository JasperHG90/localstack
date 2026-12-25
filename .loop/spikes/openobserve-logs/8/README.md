---
type: spike
title: Spike openobserve-logs/8
description: with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under a hard 1536 MiB limit run the 13 Services and Cluster Overview log panels over 24 h three times, then two tabs, then a 24 h Logs-page search, with no OOM and anon under 1380 MiB?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:47:06+00:00'
slug: openobserve-logs
n: 8
outcome_written: true
---

# Spike openobserve-logs/8

with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under a hard 1536 MiB limit run the 13 Services and Cluster Overview log panels over 24 h three times, then two tabs, then a 24 h Logs-page search, with no OOM and anon under 1380 MiB?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-o2-1536/r6_1536.py
```

## Outcome

**Holds at 1536 MiB for 24 h (exit 0): no OOM, every query 200, peak anon 1123 MiB of the 1380 MiB (90%) bar.** Same load and setup as spike:openobserve-log-dashboards/4 (4,599,540 invented lines, WAL flushed, fresh production-env container, 60 lines/s trickle); idle anon 302 MiB. OpenObserve sized itself to the limit: memory cache 384 MB, DataFusion pool 576 MB.
- 13 Services and Cluster Overview log panels, all at once over 24 h, three opens in a row: anon peaks **976, 985, 1109 MiB** (start of each open 316, 926, 852). Slowest query 1.8 s, then about 1 s.
- Two tabs (26 queries): **1123 MiB**, slowest 1.8 s. Logs-page search over 24 h (`SELECT *` LIMIT 100 and a `regexp_like` count, sent together): 835 MiB, 0.8 s. Anon fell to 394 MiB 30 s after the last step.
- Anon did not clearly level off: peaks went 976, 985, 1109, 1123 over four opens. memory.current reached 1536 at each 24 h open, which is page cache being reclaimed, not an OOM.
- Settles the 24 h part of the risk. It does not cover a longer series of opens: see the next spike for 15 opens at 1 h. Limits as before: local disk, not S3; x86; invented data; no trace or metric load at the same time.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r6_1536.py`: a copy of `/tmp/claude-1000/spike-o2-1536/r6_1536.py`, which the command used
