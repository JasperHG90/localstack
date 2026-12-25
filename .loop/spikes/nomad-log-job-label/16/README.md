---
type: spike
title: Spike nomad-log-job-label/16
description: 'R6: a poststart sidecar with task-level restart { mode = "delay" } that fails to pull, or pulls and exits 1: does the main task keep running, and does the allocation stay running past the restart interval?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:48:33+00:00'
slug: nomad-log-job-label
n: 16
outcome_written: true
---

# Spike nomad-log-job-label/16

R6: a poststart sidecar with task-level restart { mode = "delay" } that fails to pull, or pulls and exits 1: does the main task keep running, and does the allocation stay running past the restart interval?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh
```

## Outcome

Exit 0. Live, a throwaway service job on jetson-orin-nano, purged after about 150 s. Two groups, each a long-running main task plus a poststart sidecar with `restart { attempts = 1, interval = "1m", delay = "5s", mode = "delay" }`.

- **A sidecar that crashes leaves the main task alone.** In group "crash" the sidecar pulled and exited 1 each time. It restarted 5 times in 150 s, waiting out the interval once it ran out of attempts ("Exceeded allowed attempts, applying a delay"). The alloc and the main task stayed running throughout.
- **A sidecar whose image fails to pull fails the whole alloc, restart policy or not.** In group "pull" the podman driver called the pull error unrecoverable ("Not Restarting | Error was unrecoverable"). Nomad killed the main task and marked the alloc failed within 30 s. A system job does not replace a failed alloc until the job changes again.
- **So for this plan:** `poststart` with `restart { mode = "delay" }` protects Alloy from a poller that crashes or gets errors from the API. It does not protect Alloy from a failed pull of the poller's image. The image is pinned by digest, so it cannot vanish the way a tag can, but a node that cannot reach the registry at apply time would lose Alloy. Fix: pull the pinned image on all five nodes before the apply, and check after it that all five allocs are running.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/run.sh`, which the command used
- `files/job.nomad.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/job.nomad.hcl`, which the command used
- `files/report.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike15/report.py`, which the command used
