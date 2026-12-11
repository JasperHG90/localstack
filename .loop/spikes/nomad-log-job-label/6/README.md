---
type: spike
title: Spike nomad-log-job-label/6
description: does nomad-driver-podman write extra_labels onto containers, and does Alloy v1.19.2 discovery.docker read the job name and alloc id over root podman's Docker-compatible socket (radxa, podman 4.9.3)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:59:15+00:00'
slug: nomad-log-job-label
n: 6
outcome_written: false
---

# Spike nomad-log-job-label/6

does nomad-driver-podman write extra_labels onto containers, and does Alloy v1.19.2 discovery.docker read the job name and alloc id over root podman's Docker-compatible socket (radxa, podman 4.9.3)?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r1_alloy_discovery.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_alloy_discovery.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r1_alloy_discovery.py`, which the command used
