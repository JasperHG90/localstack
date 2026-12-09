---
type: spike
title: Spike openobserve-logs/6
description: does Alloy v1.19.2's planned OpenObserve leg (receiver.loki, batch 5s, otlphttp with stream-name, retry 15m, queue 1000) at 53 lines/s from 5 Alloys cost OpenObserve Enterprise v1.2.0 more memory/CPU than spike 2's direct _json load, and does a 10-minute OpenObserve outage lose any line?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:40:45+00:00'
slug: openobserve-logs
n: 6
outcome_written: false
---

# Spike openobserve-logs/6

does Alloy v1.19.2's planned OpenObserve leg (receiver.loki, batch 5s, otlphttp with stream-name, retry 15m, queue 1000) at 53 lines/s from 5 Alloys cost OpenObserve Enterprise v1.2.0 more memory/CPU than spike 2's direct _json load, and does a 10-minute OpenObserve outage lose any line?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r24/r2_alloy.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_alloy.py`: a copy of `/tmp/claude-1000/spike-logs-r24/r2_alloy.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-r24/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r24/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r24/common.py`, which the command used
