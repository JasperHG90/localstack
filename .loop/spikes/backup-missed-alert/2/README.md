---
type: spike
title: Spike backup-missed-alert/2
description: in production OpenObserve (orangepi4a, 1536 MB), how long do the backup alerts' LIKE queries on the nomad stream take over 26 h, with and without a task filter, how high does anon memory peak while each runs, and does each find today's forced-run row?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:00:09+00:00'
slug: backup-missed-alert
n: 2
outcome_written: false
---

# Spike backup-missed-alert/2

in production OpenObserve (orangepi4a, 1536 MB), how long do the backup alerts' LIKE queries on the nomad stream take over 26 h, with and without a task filter, how high does anon memory peak while each runs, and does each find today's forced-run row?

The command exited 0:

```
uv run python /tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/measure.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/measure.py`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/measure.py`, which the command used
- `files/oo_query.sh`: a copy of `/tmp/claude-1000/s/253541290305/scratchpad/spike-bma2/oo_query.sh`, which the command used
