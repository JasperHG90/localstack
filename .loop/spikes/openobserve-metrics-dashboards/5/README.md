---
type: spike
title: Spike openobserve-metrics-dashboards/5
description: 'R3: do live nomad_client_allocations_* gauges lack a job label, and can running allocations be counted per exported_job from nomad_client_allocs_memory_rss''s alloc_id?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:59:32+00:00'
slug: openobserve-metrics-dashboards
n: 5
outcome_written: true
---

# Spike openobserve-metrics-dashboards/5

R3: do live nomad_client_allocations_* gauges lack a job label, and can running allocations be counted per exported_job from nomad_client_allocs_memory_rss's alloc_id?

The command exited 0:

```
python3 -I /tmp/claude-1000/r6/nomad_labels.py
```

## Outcome

**Settles R3 (exit 0), against live Prometheus on 2026-12-09.**
- `nomad_client_allocations_running`: 5 series, one per node. Labels are node, host, node_class, node_pool, node_status, datacenter, with no `exported_job`. These gauges count allocations per node, so the old per-job selectors cannot be renamed onto them.
- `nomad_client_allocs_memory_rss` carries `exported_job`, `alloc_id`, `task_group` and `task`. `count by (exported_job) (count by (exported_job, alloc_id) (nomad_client_allocs_memory_rss))` returned 28 jobs and 36 allocations.
- So: per-job running counts and the template variables come from the per-allocation metric. Pending, failed and terminal allocations have only a per-node source.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/nomad_labels.py`: a copy of `/tmp/claude-1000/r6/nomad_labels.py`, which the command used
