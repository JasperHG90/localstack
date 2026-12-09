---
type: spike
title: Spike openobserve-metrics-dashboards/5
description: 'R3: do live nomad_client_allocations_* gauges lack a job label, and can running allocations be counted per exported_job from nomad_client_allocs_memory_rss''s alloc_id?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:59:22+00:00'
slug: openobserve-metrics-dashboards
n: 5
outcome_written: false
---

# Spike openobserve-metrics-dashboards/5

R3: do live nomad_client_allocations_* gauges lack a job label, and can running allocations be counted per exported_job from nomad_client_allocs_memory_rss's alloc_id?

The command exited 0:

```
python3 -I /tmp/claude-1000/r6/nomad_labels.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/nomad_labels.py`: a copy of `/tmp/claude-1000/r6/nomad_labels.py`, which the command used
