---
type: spike
title: Spike openobserve-databases-view/1
description: in the OpenViking v0.5.6-2 image, does env-only psycopg auto-instrumentation (instrumentation-psycopg/-dbapi at the venv's 0.61b0, PYTHONPATH=auto_instrumentation) give one CLIENT span per psycopg_pool statement under OpenViking's own TracerProvider, and do OpenObserve Enterprise v1.2.0's /db_monitoring/databases and /queries show them in the live tail and after the 900 s rollup?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T08:26:57+00:00'
slug: openobserve-databases-view
n: 1
outcome_written: false
---

# Spike openobserve-databases-view/1

in the OpenViking v0.5.6-2 image, does env-only psycopg auto-instrumentation (instrumentation-psycopg/-dbapi at the venv's 0.61b0, PYTHONPATH=auto_instrumentation) give one CLIENT span per psycopg_pool statement under OpenViking's own TracerProvider, and do OpenObserve Enterprise v1.2.0's /db_monitoring/databases and /queries show them in the live tail and after the 900 s rollup?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-dbview/dbview_spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/dbview_spike.py`: a copy of `/tmp/claude-1000/spike-dbview/dbview_spike.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/spike-dbview/probe.py`, which the command used
