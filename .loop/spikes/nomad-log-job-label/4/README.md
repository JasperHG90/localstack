---
type: spike
title: Spike nomad-log-job-label/4
description: does a Nomad agent restart with podman extra_labels keep running tasks, and do running containers gain the labels or only recreated ones (radxa, podman 4.9.3)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:57:46+00:00'
slug: nomad-log-job-label
n: 4
outcome_written: false
---

# Spike nomad-log-job-label/4

does a Nomad agent restart with podman extra_labels keep running tasks, and do running containers gain the labels or only recreated ones (radxa, podman 4.9.3)?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r3_agent_restart.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_agent_restart.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r3_agent_restart.py`, which the command used
