---
type: spike
title: Spike openobserve-logs/2
description: does OpenObserve Enterprise v1.2.0 under a 1024m limit stay under 800 MiB while taking ~1 GB/day of log lines (53 lines/s) into nomad and journal streams via _json with an o2oi_ token, plus a small trace/metric load, for 15 min, and how much disk per GB ingested?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:07:36+00:00'
slug: openobserve-logs
n: 2
outcome_written: false
---

# Spike openobserve-logs/2

does OpenObserve Enterprise v1.2.0 under a 1024m limit stay under 800 MiB while taking ~1 GB/day of log lines (53 lines/s) into nomad and journal streams via _json with an o2oi_ token, plus a small trace/metric load, for 15 min, and how much disk per GB ingested?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r23/r2_steady.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_steady.py`: a copy of `/tmp/claude-1000/spike-logs-r23/r2_steady.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r23/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r23/common.py`, which the command used
