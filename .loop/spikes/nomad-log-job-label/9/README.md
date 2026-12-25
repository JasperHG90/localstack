---
type: spike
title: Spike nomad-log-job-label/9
description: Can a task's workload identity, with a job_acl policy granting only read-job, list its node's allocations (alloc id to job) over the Nomad Task API socket on podman 3.4.4 (jetson) and 4.9.3 (radxa), and at what memory?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:30:34+00:00'
slug: nomad-log-job-label
n: 9
outcome_written: true
---

# Spike nomad-log-job-label/9

Can a task's workload identity, with a job_acl policy granting only read-job, list its node's allocations (alloc id to job) over the Nomad Task API socket on podman 3.4.4 (jetson) and 4.9.3 (radxa), and at what memory?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike9/run.sh
```

## Outcome

Exit 0, live. A throwaway ACL policy granting only `namespace "default" { capabilities = ["read-job"] }`, attached with `-job spike-nomad-allocs`, and a throwaway batch job with one group pinned to each node. Its task, on podman with `identity { env = true }` and `NODE_ID = "${node.unique.id}"`, ran the poller (`files/nomad_alloc_targets.py`) once. Both job and policy were removed afterwards (checked).

- **jetson-orin-nano (podman 3.4.4):** `GET /v1/allocations?filter=NodeID == "<id>"` over `${NOMAD_SECRETS_DIR}/api.sock` returned 61 allocs, all with a job id, embark among them. The list includes terminal allocs Nomad has not yet collected.
- **radxa-dragon-q6a (podman 4.9.3):** 16 allocs, including `oauth2-proxy` and `oauth2-proxy-registry-ui`.
- **Peak RSS** of the poller was about 16 MB on each.
- **`read-job` is enough.** No `node` rule and no brokered token were needed. The source does not touch the container runtime, so container networks do not matter.
- **Memory oversubscription is off** on this cluster (Nomad warned that `memory_max` is ignored), so a task's `memory` is its hard limit.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/run.sh`, which the command used
- `files/job.nomad.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/job.nomad.hcl`, which the command used
- `files/policy.hcl`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/policy.hcl`, which the command used
- `files/nomad_alloc_targets.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike9/nomad_alloc_targets.py`, which the command used
