---
type: spike
title: Spike nomad-log-job-label/4
description: does a Nomad agent restart with podman extra_labels keep running tasks, and do running containers gain the labels or only recreated ones (radxa, podman 4.9.3)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:58:31+00:00'
slug: nomad-log-job-label
n: 4
outcome_written: true
---

# Spike nomad-log-job-label/4

does a Nomad agent restart with podman extra_labels keep running tasks, and do running containers gain the labels or only recreated ones (radxa, podman 4.9.3)?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r3_agent_restart.py
```

## Outcome

Live on radxa-dragon-q6a (arm64, podman 4.9.3, not 3.4.4; driver binary dated 2025-12-10). The Nomad agent was restarted with `extra_labels` set: 17 of 18 running containers kept their IDs, and Redis (0bdb41b7e6bf) was not restarted. The 18th, dash `backend`, was recreated about 6 s after the agent came back. Its template mints a dynamic `nomad/creds/dash_read` token with `change_mode = restart`, and the journal shows "Restart Signaled: Template with change_mode restart", not a failed driver reattach. The same thing happened at 07:44, before the spike, and again on the restore restart.
Running containers did not gain labels: 0 of 17 that kept their ID. Only containers created after the change carry them: the dash backend, and ov-sync-consumer once `podman stop` made Nomad recreate it (28 s). Both got `com.hashicorp.nomad.{alloc_id,job_name,task_group_name,task_name,namespace,node_name}`, for example `com.hashicorp.nomad.job_name=ov-sync-consumer`. The keys carry the `com.hashicorp.nomad.` prefix, not bare `job_name`.
The exit is 1 by design. An agent restart keeps tasks (first half of R3 does not hold, except for tasks with dynamic-secret templates set to `change_mode = restart`). The second half of R3 holds: labels need every alloc to be recreated, so full `nomad_job` coverage waits for each job's next restart or a forced one. The config was restored (sha matches), Nomad restarted, and 18 of 18 baseline containers are running. One node, one sample.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_agent_restart.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r3_agent_restart.py`, which the command used
