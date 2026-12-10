---
type: spike
title: Spike openobserve-databases-view/2
description: does a psycopg CLIENT span per OpenViking statement (2x the live peak rate, 4.1/s, on production-peak background spans) plus the db_monitoring rollup and 24 h Databases page reads keep OpenObserve Enterprise v1.2.0 under 1536m without OOM, and how far above idle does anon go?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:01:49+00:00'
slug: openobserve-databases-view
n: 2
outcome_written: false
---

# Spike openobserve-databases-view/2

does a psycopg CLIENT span per OpenViking statement (2x the live peak rate, 4.1/s, on production-peak background spans) plus the db_monitoring rollup and 24 h Databases page reads keep OpenObserve Enterprise v1.2.0 under 1536m without OOM, and how far above idle does anon go?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-dbload/dbload_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbload_spike.py`: a copy of `/tmp/claude-1000/spike-dbload/dbload_spike.py`, which the command used
- `files/live_counts.py`: a copy of `/tmp/claude-1000/spike-dbload/live_counts.py`, which the command used
