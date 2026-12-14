---
type: spike
title: Spike backup-missed-alert/2
description: in production OpenObserve (orangepi4a, 1536 MB), how long do the backup alerts' LIKE queries on the nomad stream take over 26 h, with and without a task filter, how high does anon memory peak while each runs, and does each find today's forced-run row?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:00:22+00:00'
slug: backup-missed-alert
n: 2
outcome_written: true
---

# Spike backup-missed-alert/2

in production OpenObserve (orangepi4a, 1536 MB), how long do the backup alerts' LIKE queries on the nomad stream take over 26 h, with and without a task filter, how high does anon memory peak while each runs, and does each find today's forced-run row?

The command exited 0:

```
uv run python /tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/measure.py
```

## Outcome

**Cheap in production (exit 0): each 26 h query took 0.05 to 0.45 s (OpenObserve `took`; 1.1 to 2.3 s wall including the ssh tunnel). The highest anon peak was 769 MiB, 11 to 31 MiB above where it started, with no OOM (oom_kill 0 to 0).** orangepi4a, 2026-12-14 ~13:00 UTC, one query at a time, anon sampled from the container cgroup every 0.5 s; idle anon 758 MiB, memory.current about 1344 MiB (page cache).
- Q1t (s3, `task = 'sync'`): 357 ms, anon 758 to 769. Q2t (postgres, `task = 'upload'`): 52 ms, 733 to 733. Q1 (s3, no filter): 453 ms, 729 to 756. Q2 (postgres, no filter): 435 ms, 726 to 757. Overall anon peak over the run: 797 MiB.
- Every query scanned the same 520 MB / ~665k records: the `task` filter does not narrow the scan, so it buys nothing for cost. It is still useful for correctness. Q2t's 52 ms is probably a warm cache from Q1t.
- Each query returned exactly 1 row, today's forced run: s3 at 12:42:26, postgres at 12:49:04 UTC.
- Settles R2: an hourly check adds well under 1 s of query time and about 30 MiB of short-lived anon, far from the 1380 MiB bar. Limits: one run per query, at a quiet hour, with the nomad stream at ~665k records over 26 h. The 24 h OOMs came from dashboards that sent many queries at once, which this run did not reproduce.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/measure.py`, which the command used
- `files/oo_query.sh`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/oo_query.sh`, which the command used
