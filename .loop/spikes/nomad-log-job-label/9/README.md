---
type: spike
title: Spike nomad-log-job-label/9
description: Can a task's workload identity, with a job_acl policy granting only read-job, list its node's allocations (alloc id to job) over the Nomad Task API socket on podman 3.4.4 (jetson) and 4.9.3 (radxa), and at what memory?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:26:42+00:00'
slug: nomad-log-job-label
n: 9
outcome_written: false
---

# Spike nomad-log-job-label/9

Can a task's workload identity, with a job_acl policy granting only read-job, list its node's allocations (alloc id to job) over the Nomad Task API socket on podman 3.4.4 (jetson) and 4.9.3 (radxa), and at what memory?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike9/run.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/run.sh`, which the command used
- `files/job.nomad.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/job.nomad.hcl`, which the command used
- `files/policy.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/policy.hcl`, which the command used
- `files/nomad_alloc_targets.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/nomad_alloc_targets.py`, which the command used
