---
type: spike
title: Spike nomad-log-job-label/8
description: Does podman 3.4.4 report networks for host-network containers in containers/json, which Alloy discovery.docker needs to make a target (live, all five nodes)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:35:50+00:00'
slug: nomad-log-job-label
n: 8
outcome_written: true
---

# Spike nomad-log-job-label/8

Does podman 3.4.4 report networks for host-network containers in containers/json, which Alloy discovery.docker needs to make a target (live, all five nodes)?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/networks_by_podman.sh
```

## Outcome

Exit 0. Read-only queries of each node's root podman socket.

- **Podman 3.4.4 reports no network for host-network containers.** On jetson-orin-nano, 5 of 5 running containers have an empty `NetworkSettings.Networks` (and no `HostConfig.NetworkMode`). On orangepi4a, 7 of 9 do. Podman 4.9.3 (radxa, ubuntu, firebat) reports `host` for every container: 0 with no network.
- **So discovery.docker finds no target for them.** Alloy's `discovery.docker` makes one target per reported network. Through the proxy with the job's flags (`files/proxycheck.sh`), jetson gave 1 target, which was the throwaway bridge-network busybox, and no target with a job name, although 3 of its containers carry `com.hashicorp.nomad.job_name` (embark among them). radxa gave 21 targets, 2 jobs named. spike:nomad-log-job-label/3 missed this because its test container used a bridge network.
- **R1 holds on the two jammy nodes.** Every task there uses `network_mode = "host"`, so nomad_job would never appear for jobs on jetson-orin-nano or orangepi4a. `oauth2-proxy-openobserve` runs on orangepi4a, so O3's outcome (three distinct values for task=oauth2-proxy) cannot be met with this design.
- **Also found in the same run:** the proxy image has no passwd file, so `--user root` fails with "unable to find user root". `--user 0:0` works. With it, on both 3.4.4 and 4.9.3, `_ping`, `version`, `containers/json` and `networks` answered 200, a POST stop got 405 and inspect and logs got 403, and the throwaway target kept running.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/networks_by_podman.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/networks_by_podman.sh`, which the command used
- `files/proxycheck.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/proxycheck.sh`, which the command used
