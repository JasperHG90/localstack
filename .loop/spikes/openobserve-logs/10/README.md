---
type: spike
title: Spike openobserve-logs/10
description: under 1536 MiB with one day's logs, do OpenObserve's 1 h dashboard peaks level off over 60 opens 60 s apart, or fall back after 10 minutes idle?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T09:57:25+00:00'
slug: openobserve-logs
n: 10
outcome_written: false
---

# Spike openobserve-logs/10

under 1536 MiB with one day's logs, do OpenObserve's 1 h dashboard peaks level off over 60 opens 60 s apart, or fall back after 10 minutes idle?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-o2-long/r8_long_series.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r8_long_series.py`: a copy of `/tmp/claude-1000/spike-o2-long/r8_long_series.py`, which the command used
