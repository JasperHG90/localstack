---
type: spike
title: Spike tempo-to-openobserve/1
description: can OpenObserve v1.2.0 answer the five OpenViking Tempo panels (count by ov_retrieval.outcome, p95 duration by span name, avg keyword_hits and pg rows) as SQL time series over its traces stream?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:52:50+00:00'
slug: tempo-to-openobserve
n: 1
outcome_written: false
---

# Spike tempo-to-openobserve/1

can OpenObserve v1.2.0 answer the five OpenViking Tempo panels (count by ov_retrieval.outcome, p95 duration by span name, avg keyword_hits and pg rows) as SQL time series over its traces stream?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-tracesql/tracesql.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tracesql.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-tracesql/tracesql.py`, which the command used
