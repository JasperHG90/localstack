---
type: spike
title: Spike nomad-log-job-label/14
description: Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much memory does the poller need for a 300-alloc response under a hard 16 MB limit with no swap?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:40:54+00:00'
slug: nomad-log-job-label
n: 14
outcome_written: true
---

# Spike nomad-log-job-label/14

Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much memory does the poller need for a 300-alloc response under a hard 16 MB limit with no swap?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh
```

## Outcome

Exit 0. Read-only on the nodes, local docker for the poller.

- **Alloy was not OOM-killed in the last 7 days on any node** (kernel log), at its 128 MB hard limit. Nomad's allocation metrics show its cgroup usage, page cache included, touching 128 MB on jetson-orin-nano and orangepi4a over those 7 days (`files/alloy_memory_peak.sh`). Usage there is page cache the kernel reclaims, not memory Alloy needs.
- **Alloy's Go runtime, from its own /metrics:** heap in use 35 to 63 MiB, next GC target 56 to 85 MiB, runtime total (`go_memstats_sys_bytes`, which counts memory already returned to the OS) 59 to 113 MiB. jetson 88, radxa 113, the rest under 73.
- **The poller under a hard 16 MB limit with no swap, on the pinned python:3.13-alpine,** wrote all 300 targets of a 300-alloc response (5x jetson's 60 allocs; task_states=false, real stub size) without an OOM. Anonymous RSS 9.0 MB, cgroup peak 14.0 MiB.
- **So:** the poller gets 20 MB, which leaves about 6 MB above that 5x-load peak. Alloy gets the other 108 MB, with `GOMEMLIMIT=92MiB` so its Go garbage collector holds the runtime under the limit. 92 MiB is above every node's current next-GC target (85 MiB at most). The job's total stays 128 MB, so placement on the full nodes is unchanged.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/memory_evidence.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh`, which the command used
- `files/poller_memory.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/poller_memory.py`, which the command used
- `files/alloy_memory_peak.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/alloy_memory_peak.sh`, which the command used
