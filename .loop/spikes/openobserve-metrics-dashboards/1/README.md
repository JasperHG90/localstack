---
type: spike
title: Spike openobserve-metrics-dashboards/1
description: does Prometheus v3.2.1 remote_write land metrics in OpenObserve Enterprise v1.2.0 with an ingest-only o2oi_ token (401 on PromQL query and search), survive an OpenObserve outage, and can OpenObserve's PromQL run every query in the cluster-overview, nomad and seaweedfs Grafana dashboards?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T13:48:41+00:00'
slug: openobserve-metrics-dashboards
n: 1
outcome_written: false
---

# Spike openobserve-metrics-dashboards/1

does Prometheus v3.2.1 remote_write land metrics in OpenObserve Enterprise v1.2.0 with an ingest-only o2oi_ token (401 on PromQL query and search), survive an OpenObserve outage, and can OpenObserve's PromQL run every query in the cluster-overview, nomad and seaweedfs Grafana dashboards?

The command exited 2:

```
uv run python /tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_metrics.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_metrics.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/spike_metrics.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/common.py`, which the command used
- `files/exprs.json`: a copy of `/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/exprs.json`, which the command used
