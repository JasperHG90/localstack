---
type: spike
title: Spike openobserve-logs/8
description: with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under a hard 1536 MiB limit run the 13 Services and Cluster Overview log panels over 24 h three times, then two tabs, then a 24 h Logs-page search, with no OOM and anon under 1380 MiB?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:46:46+00:00'
slug: openobserve-logs
n: 8
outcome_written: false
---

# Spike openobserve-logs/8

with one day's logs on disk (4.6M lines, WAL flushed), does OpenObserve Enterprise v1.2.0 under a hard 1536 MiB limit run the 13 Services and Cluster Overview log panels over 24 h three times, then two tabs, then a 24 h Logs-page search, with no OOM and anon under 1380 MiB?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-o2-1536/r6_1536.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r6_1536.py`: a copy of `/tmp/claude-1000/spike-o2-1536/r6_1536.py`, which the command used
