---
type: spike
title: Spike mlflow-to-openobserve/2
description: does orangepi4a have Nomad-unreserved memory, CPU, OS headroom and disk for OpenObserve (1024 MB, 500 MHz) once MLflow (1536 MB, 1000 MHz) leaves?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T14:59:58+00:00'
slug: mlflow-to-openobserve
n: 2
outcome_written: true
---

# Spike mlflow-to-openobserve/2

does orangepi4a have Nomad-unreserved memory, CPU, OS headroom and disk for OpenObserve (1024 MB, 500 MHz) once MLflow (1536 MB, 1000 MHz) leaves?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-memory/openobserve_room.py
```

## Outcome

orangepi4a has room. Prometheus shows Nomad has 488 MB and 8128 MHz unallocated there now. Adding back MLflow's 1536 MB and 1000 MHz (`mlflow.hcl`) gives 2024 MB and 9128 MHz. A 1024 MB / 500 MHz OpenObserve reservation leaves 1000 MB and 8628 MHz.
OS headroom: MemAvailable is 1775 MiB of 3848 MiB with MLflow still running. That is 1300 MiB above OpenObserve's measured peak RSS (475 MiB, spike:mlflow-to-openobserve/1) before MLflow's own RSS comes back. Disk: 911 GB free on `/`, where the mkdir-plugin host volumes live.
This rules out the "no node for it" outcome on memory, CPU and disk, so it settles risk 3. Limits: this is one snapshot. The OpenObserve RSS comes from a near-empty instance, so a heavier trace load could grow it toward the 1024 MB cap. SeaweedFS shares the node, and its page cache counts toward MemAvailable.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/openobserve_room.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-memory/openobserve_room.py`, which the command used
