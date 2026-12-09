---
type: spike
title: Spike openobserve-infra-views/9
description: does the contrib 0.166.0 hostmetrics collector run 10 minutes under a hard 128 MiB cap (no swap) with GOMEMLIMIT=100MiB and memory_limiter 100/20, without OOM kill or restart, and still deliver the six streams and Hosts list?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:32:56+00:00'
slug: openobserve-infra-views
n: 9
outcome_written: true
---

# Spike openobserve-infra-views/9

does the contrib 0.166.0 hostmetrics collector run 10 minutes under a hard 128 MiB cap (no swap) with GOMEMLIMIT=100MiB and memory_limiter 100/20, without OOM kill or restart, and still deliver the six streams and Hosts list?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-infra-cap/capped.py 128
```

## Outcome

Exit 0, 12/12 checks, at **128 MiB** (160 not needed). This is spike 8's script with the collector under `--memory=128m --memory-swap=128m`, `GOMEMLIMIT=100MiB` and `memory_limiter` (check_interval 1s, limit_mib 100, spike_limit_mib 20) first in the pipeline.
- **Memory:** OOMKilled false, RestartCount 0 (with `--restart=on-failure`), same pid for 601 s. VmHWM peak **55.4 MiB**, against 198.7 MiB uncapped in spike 8. RSS after 2 min was 45.3 / 48.1 / 49.4 MiB (min/median/max), and docker stats showed 65.2 MiB of the 128 MiB cgroup at the end. So spike 8's startup peak was the Go GC deferring collection. With GOMEMLIMIT the heap stays small, and the limiter never fired (0 log lines).
- It still delivers: exactly the 6 streams, the Hosts list row `{host_name=invented-node-02, os_type=linux}`, Hosts memory % within 3 points, `/` and `/var/lib/docker` matching df, interfaces matching, 0 warn or error lines.
- This settles the plan-review p1 risk **for a 128 MiB hard limit**. It does not show that 96 MiB is safe. Limits: ran once, under docker on one amd64 OrbStack VM, not Nomad or podman, and not on the arm64 nodes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/capped.py`: a copy of `/tmp/claude-1000/spike-infra-cap/capped.py`, which the command used
