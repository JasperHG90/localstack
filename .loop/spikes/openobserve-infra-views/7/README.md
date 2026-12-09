---
type: spike
title: Spike openobserve-infra-views/7
description: does the OTel Collector contrib 0.166.0 image (multi-arch digest, uid 10001, host network, / ro at /hostfs) with only hostmetrics report the host's memory total, filesystems and interfaces, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:06:19+00:00'
slug: openobserve-infra-views
n: 7
outcome_written: true
---

# Spike openobserve-infra-views/7

does the OTel Collector contrib 0.166.0 image (multi-arch digest, uid 10001, host network, / ro at /hostfs) with only hostmetrics report the host's memory total, filesystems and interfaces, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Exit 1, 8/9 checks: rerun of spike 6 with the memory check fixed. Under **docker, not podman** (podman untested), contrib collector 0.166.0 (index `sha256:3e18fe04...ad7f`, lists linux/amd64 and linux/arm64) ran as uid 10001, `--net=host`, `/` ro at `/hostfs`, for 601 s. It created **exactly the 6 metrics streams**, the Hosts list PromQL returned `{host_name=invented-node-02, os_type=linux}`, and the log had 0 warn or error lines. `/` and `/var/lib/docker` came within 0.01% of `df`, and the interfaces matched the host (veth/br- aside). RSS held at 50-62 MiB (median 53) after 2 min, with a VmHWM peak of 200 MiB in the first 90 s.
- **Failed: memory total.** `sum by (host_name)(last_over_time(system_memory_usage[5m]))` = 22.92 GB vs MemTotal 16.81 GB (**+36.4%**). The `slab_reclaimable` (3.90 GB) and `slab_unreclaimable` (0.42 GB) states overlap the others, so summing every state counts them twice. Even without the slab states the sum is 18.61 GB (+10.7%), so `used` is not total - free - buffered - cached here (it may be total - available). This ran on an OrbStack VM, and nothing compared it with a /proc/meminfo snapshot taken at the same moment.
- This settles R4 (arch and digest), R5 (RSS) and the streams and Hosts-list part of R1/R2 under docker. For R3, memory total cannot be derived by summing `system_memory_usage` states. A page that shows total memory needs another source, such as `used / utilization` for state=used (spike 6 found the `/ ignoring()` form returned nothing in O2), or a re-enabled `system.memory.limit`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
