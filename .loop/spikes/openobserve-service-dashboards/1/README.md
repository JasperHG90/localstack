---
type: spike
title: Spike openobserve-service-dashboards/1
description: does the curated OpenObserve keep list (26 existing names plus the kept panels' names) fit 3,000 live Prometheus series, with job scoping on shared names and thinned le buckets?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:37:03+00:00'
slug: openobserve-service-dashboards
n: 1
outcome_written: false
---

# Spike openobserve-service-dashboards/1

does the curated OpenObserve keep list (26 existing names plus the kept panels' names) fit 3,000 live Prometheus series, with job scoping on shared names and thinned le buckets?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-dash-r3/count.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/count.py`: a copy of `/tmp/claude-1000/spike-dash-r3/count.py`, which the command used
