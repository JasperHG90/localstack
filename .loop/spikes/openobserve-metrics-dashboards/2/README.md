---
type: spike
title: Spike openobserve-metrics-dashboards/2
description: does OpenObserve Enterprise v1.2.0 answer PromQL for remote-written metric names with capital letters (node_memory_MemTotal_bytes, SeaweedFS_*) as the Grafana dashboards write them, or only under a lowercased name?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:51:41+00:00'
slug: openobserve-metrics-dashboards
n: 2
outcome_written: false
---

# Spike openobserve-metrics-dashboards/2

does OpenObserve Enterprise v1.2.0 answer PromQL for remote-written metric names with capital letters (node_memory_MemTotal_bytes, SeaweedFS_*) as the Grafana dashboards write them, or only under a lowercased name?

The command exited 1:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_case.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_case.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_case.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/common.py`, which the command used
