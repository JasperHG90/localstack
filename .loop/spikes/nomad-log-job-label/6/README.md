---
type: spike
title: Spike nomad-log-job-label/6
description: does nomad-driver-podman write extra_labels onto containers, and does Alloy v1.19.2 discovery.docker read the job name and alloc id over root podman's Docker-compatible socket (radxa, podman 4.9.3)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:59:28+00:00'
slug: nomad-log-job-label
n: 6
outcome_written: true
---

# Spike nomad-log-job-label/6

does nomad-driver-podman write extra_labels onto containers, and does Alloy v1.19.2 discovery.docker read the job name and alloc id over root podman's Docker-compatible socket (radxa, podman 4.9.3)?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r1_alloy_discovery.py
```

## Outcome

Live on radxa-dragon-q6a (arm64, podman 4.9.3, not 3.4.4). A throwaway grafana/alloy:v1.19.2 container pointed `discovery.docker` at the root podman socket. Within 11 s it exported 20 targets. The ov-sync-consumer container, recreated in spike:nomad-log-job-label/4 while `extra_labels` was set, carried `__meta_docker_container_label_com_hashicorp_nomad_job_name=ov-sync-consumer` and `..._alloc_id=7de15183-...`, plus task_group_name, task_name, namespace and node_name. It still carried them after the config was restored: labels persist on the container.
This rules out both halves of R1. The driver does write `extra_labels`, and Alloy does read them over podman's Docker-compatible API. R1 is settled for podman 4.9.3. The jammy nodes' podman 3.4.4 was not tested. The relabel rule must use the prefixed key `__meta_docker_container_label_com_hashicorp_nomad_job_name`, not `..._label_job_name` as the plan wrote. The run read the socket directly, not through socket-proxy (that is R5). The Alloy container and its config file were removed (no leftovers).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_alloy_discovery.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r1r3/r1_alloy_discovery.py`, which the command used
