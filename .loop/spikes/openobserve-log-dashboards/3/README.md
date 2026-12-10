---
type: spike
title: Spike openobserve-log-dashboards/3
description: with one day's log volume (4.6M lines, ~1 GB) in OpenObserve Enterprise v1.2.0 under a 1024m limit, do the Services and Cluster Overview log panel queries run all at once over 24 h without OOM, and what are peak memory and latency?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:05:46+00:00'
slug: openobserve-log-dashboards
n: 3
outcome_written: false
---

# Spike openobserve-log-dashboards/3

with one day's log volume (4.6M lines, ~1 GB) in OpenObserve Enterprise v1.2.0 under a 1024m limit, do the Services and Cluster Overview log panel queries run all at once over 24 h without OOM, and what are peak memory and latency?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-logdash-mem/r3_volume.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_volume.py`: a copy of `/tmp/claude-1000/spike-logdash-mem/r3_volume.py`, which the command used
