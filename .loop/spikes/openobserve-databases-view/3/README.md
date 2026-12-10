---
type: spike
title: Spike openobserve-databases-view/3
description: under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:40:00+00:00'
slug: openobserve-databases-view
n: 3
outcome_written: false
---

# Spike openobserve-databases-view/3

under a hard 1536m limit with one day of logs, live psycopg CLIENT spans at 4.1/s, db_monitoring rollups and 24 h Databases reads, does OpenObserve Enterprise v1.2.0 also hold three 24 h opens of the 13 log panels and two tabs with peak anon under 1380 MiB and no OOM?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-combined/combined_1536.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/combined_1536.py`: a copy of `/tmp/claude-1000/spike-combined/combined_1536.py`, which the command used
