---
type: spike
title: Spike mlflow-tracing/5
description: which Nomad node has unreserved room for MLflow (768 MB, 500 MHz)
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T06:43:23+00:00'
slug: mlflow-tracing
n: 5
outcome_written: true
---

# Spike mlflow-tracing/5

which Nomad node has unreserved room for MLflow (768 MB, 500 MHz)

The command exited 0:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r3/node_room.sh
```

## Outcome

## Outcome

Run by the operator with a read-only `dash_read` Nomad token (the session's deploy token cannot read nodes; spike 4). Unreserved per Nomad (total minus node reservation minus running allocations):

| Node | Memory free | CPU free | Fits 768 MB / 500 MHz |
|---|---|---|---|
| orangepi4a | 2024 MB | 9128 MHz | yes |
| jetson-orin-nano | 1027 MB | 5268 MHz | yes |
| radxa-dragon-q6a | 470 MB | 2589 MHz | no |
| ubuntu | 136 MB | 3500 MHz | no |
| firebat | 9243 MB | 100 MHz | no (CPU) |

orangepi4a has the most room and the operator chose it. These are Nomad's reservation numbers, not `free -m`; the job's memory limit is what Nomad enforces.

## Settles risk 3

yes

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
