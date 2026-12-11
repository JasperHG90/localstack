---
type: spike
title: Spike nomad-log-job-label/15
description: 'R6: with a poststart sidecar whose image never pulls and a task-level restart { mode = "delay" }, does the main task start and keep running, and does the allocation stay running past the restart interval instead of failing?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:48:30+00:00'
slug: nomad-log-job-label
n: 15
outcome_written: true
---

# Spike nomad-log-job-label/15

R6: with a poststart sidecar whose image never pulls and a task-level restart { mode = "delay" }, does the main task start and keep running, and does the allocation stay running past the restart interval instead of failing?

The command exited 1:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh
```

## Outcome

Exit 1, superseded by spike:nomad-log-job-label/16: its status printer had a quoting bug, so it printed no states. Its events agree with spike 16: an image that fails to pull is "unrecoverable", the sidecar is not restarted, and the alloc goes unhealthy.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh`, which the command used
- `files/job.nomad.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/job.nomad.hcl`, which the command used
