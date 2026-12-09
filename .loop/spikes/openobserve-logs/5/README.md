---
type: spike
title: Spike openobserve-logs/5
description: how many alloc-log lines does the largest node hold, and does replaying that many lines through Alloy v1.19.2's planned OpenObserve leg (fresh timestamps, Alloy's natural read speed) keep OpenObserve Enterprise v1.2.0 under ~900 MiB with a 1024m limit?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:13:05+00:00'
slug: openobserve-logs
n: 5
outcome_written: false
---

# Spike openobserve-logs/5

how many alloc-log lines does the largest node hold, and does replaying that many lines through Alloy v1.19.2's planned OpenObserve leg (fresh timestamps, Alloy's natural read speed) keep OpenObserve Enterprise v1.2.0 under ~900 MiB with a 1024m limit?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-logs-r24/r4_replay.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_replay.py`: a copy of `/tmp/claude-1000/spike-logs-r24/r4_replay.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-r24/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r24/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r24/common.py`, which the command used
