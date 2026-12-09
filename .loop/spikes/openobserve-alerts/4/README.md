---
type: spike
title: Spike openobserve-alerts/4
description: does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:02:03+00:00'
slug: openobserve-alerts
n: 4
outcome_written: true
---

# Spike openobserve-alerts/4

does OpenObserve Enterprise v1.2.0 fire a scheduled PromQL alert over Prometheus remote-written metrics once per series with instance/provider labels in the destination template, and do absent()/absent_over_time() return 1 for a missing series or stream (query API and alert)?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-alerts-r23/spike_alerts.py r2
```

## Outcome

**Did not run: the docker host ran out of disk (exit 1).** `docker run` for Prometheus failed with "no space left on device" during setup, and even the ingestion-token call came back empty, so no alert was created and nothing about R2 was measured. The disk was being filled by something outside this spike's containers. Spike 6 repeats the run with OpenObserve's and Prometheus's data on tmpfs. This spike does not settle R2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_alerts.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/spike_alerts.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-alerts-r23/common.py`, which the command used
