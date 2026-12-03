---
type: spike
title: Spike mlflow-oom/1
description: does orangepi4a still have 768 MB unreserved memory to raise mlflow from 768 to 1536 MB?
tags:
- spike
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:35:30+00:00'
slug: mlflow-oom
n: 1
outcome_written: true
---

# Spike mlflow-oom/1

does orangepi4a still have 768 MB unreserved memory to raise mlflow from 768 to 1536 MB?

The command exited 0:

```
uv run python /tmp/claude-1000/s/348648203568/scratchpad/spike-r1/orangepi_room.py
```

## Outcome

orangepi4a (node 8bc24183) now runs 5 allocations reserving 2080 MB: ov-dash 512, alloy 128, node-exporter 64, seaweedfs 608, mlflow 768. That is 768 MB more than the 1312 MB at `spike:mlflow-tracing/5`, all of it mlflow itself.
Unreserved memory is 3848 MB total minus 512 MB node reservation = 3336 MB (from mlflow-tracing/5), so 1256 MB is free today. Raising mlflow by 768 MB to 1536 MB fits, leaving 488 MB.
Rules out "seaweedfs or another new job took the room": nothing else landed on the node since mlflow-tracing/5.
Limit: the deploy token cannot read `/v1/nodes`, so the total and the reservation are taken from mlflow-tracing/5 (2026-11-30), not read again. Nomad reservation numbers, not `free -m`.
Settles risk 1: yes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/orangepi_room.py`: a copy of `/tmp/claude-1000/s/348648203568/scratchpad/spike-r1/orangepi_room.py`, which the command used
