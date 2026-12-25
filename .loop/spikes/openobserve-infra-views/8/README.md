---
type: spike
title: Spike openobserve-infra-views/8
description: does the OpenObserve v1.2.0 Hosts page memory % (system_memory_utilization{state=used}) from the contrib 0.166.0 hostmetrics collector (uid 10001, host net, / ro at /hostfs) match the host's own used% within 3 points, with the six streams, Hosts list, filesystems, interfaces and 10-minute RSS still passing?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:18:47+00:00'
slug: openobserve-infra-views
n: 8
outcome_written: true
---

# Spike openobserve-infra-views/8

does the OpenObserve v1.2.0 Hosts page memory % (system_memory_utilization{state=used}) from the contrib 0.166.0 hostmetrics collector (uid 10001, host net, / ro at /hostfs) match the host's own used% within 3 points, with the six streams, Hosts list, filesystems, interfaces and 10-minute RSS still passing?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Exit 0, 9/9 checks. This is spike 7's script with only the memory check changed, to the one the Hosts page makes. The v1.2.0 `hostsQueries` chunk runs instant `system_memory_utilization{F}` and `system_memory_usage{F}` queries. The page shows `utilization{state=used}*100` as memory %, and the median over states of usage/utilization as total.
- **Memory:** the page showed **53.93%**. A /proc/meminfo snapshot taken 0.3 s after the query gave (Total-Available)/Total **53.70%**, and the classic (Total-Free-Buffers-Cached-SReclaimable)/Total gave 48.05%. So `used` follows MemAvailable. The page's derived total was 16,808,411,136 bytes, equal to MemTotal. Spike 7's failure was the wrong question: the page never sums states.
- The other checks match spikes 6 and 7. The index digest is pinned and lists amd64 and arm64, the collector ran as uid 10001 with host network and `/` ro at `/hostfs`, and it created exactly the 6 streams. The Hosts list showed `{host_name=invented-node-02, os_type=linux}`. `/` and `/var/lib/docker` equal `df`, the interfaces match (veth/br- aside), and the log had 0 warn or error lines. RSS held at 47-80 MiB (median 54) after 2 min, with a VmHWM peak of 199 MiB.
- This settles R1, R2, R3, R4 and R5 **under docker only**. Podman is untested. Ran once, on one OrbStack VM. The meminfo was read from the devcontainer, which shares the host kernel, and its MemTotal matched the nsenter reading.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
