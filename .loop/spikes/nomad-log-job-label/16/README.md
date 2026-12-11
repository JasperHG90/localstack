---
type: spike
title: Spike nomad-log-job-label/16
description: 'R6: a poststart sidecar with task-level restart { mode = "delay" } that fails to pull, or pulls and exits 1: does the main task keep running, and does the allocation stay running past the restart interval?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:48:11+00:00'
slug: nomad-log-job-label
n: 16
outcome_written: false
---

# Spike nomad-log-job-label/16

R6: a poststart sidecar with task-level restart { mode = "delay" } that fails to pull, or pulls and exits 1: does the main task keep running, and does the allocation stay running past the restart interval?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh`, which the command used
- `files/job.nomad.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/job.nomad.hcl`, which the command used
- `files/report.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/report.py`, which the command used
