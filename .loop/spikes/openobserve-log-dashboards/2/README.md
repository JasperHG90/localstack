---
type: spike
title: Spike openobserve-log-dashboards/2
description: can OpenObserve Enterprise v1.2.0 SQL on logs streams express the planned panels (case-insensitive word-boundary regex on body, histogram count by task/host, top-20 GROUP BY, newest 100 with LIKE, one query over nomad and journal, a last-5-minutes stat), and does a v8 stream_type logs dashboard save and run?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:49:46+00:00'
slug: openobserve-log-dashboards
n: 2
outcome_written: false
---

# Spike openobserve-log-dashboards/2

can OpenObserve Enterprise v1.2.0 SQL on logs streams express the planned panels (case-insensitive word-boundary regex on body, histogram count by task/host, top-20 GROUP BY, newest 100 with LIKE, one query over nomad and journal, a last-5-minutes stat), and does a v8 stream_type logs dashboard save and run?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/r2_sql.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_sql.py`: a copy of `/tmp/claude-1000/spike-logviews/r2_sql.py`, which the command used
- `files/seed.py`: a copy of `/tmp/claude-1000/spike-logviews/seed.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
