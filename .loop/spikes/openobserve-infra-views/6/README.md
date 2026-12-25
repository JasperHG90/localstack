---
type: spike
title: Spike openobserve-infra-views/6
description: does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:27:16+00:00'
slug: openobserve-infra-views
n: 6
outcome_written: true
---

# Spike openobserve-infra-views/6

does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Exit 1, 8/9 checks. The one failure is a bug in the check, not in the collector. Contrib collector 0.166.0 (index `sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f`, which lists linux/amd64 and linux/arm64) ran under **docker, not podman** (podman is not installed), as image user uid 10001, `--net=host`, `/` ro at `/hostfs` (`root_path`), for 10 min.
- **Exactly 6 metrics streams**, the six the page reads, and no resource or scope streams. Per-metric `enabled: false` is enough. The Hosts list PromQL returned `{host_name=invented-node-02, os_type=linux}`. There were 0 warn or error lines once the components used their new names (`host_metrics`, `otlp_http`, `basic_auth`).
- **Host view:** interfaces matched the host (veth/br- aside). `/` and `/var/lib/docker` summed exactly to the host's `df` size. Failed check: memory total, because the `usage / ignoring() utilization` PromQL returned no series in O2, so it compared nothing. Memory comes from `/proc/meminfo`, which spike 3 showed matches the host even without the bind.
- **The filesystem scraper needs `include_virtual_filesystems: true`.** With the default it silently sent 0 points here (spike 4). Add `exclude_mount_points` (regexp `^/run/.+`, `^/var/lib/(docker|containers)/.+`) to drop container netns and overlay mounts, which otherwise give permission-denied errors for uid 10001. Whether the default works on real ext4 nodes is untested.
- **RSS:** steady 48-62 MiB (median 52) after 2 min. Peak VmHWM was 198 MiB in the first 90 s.
This settles R4's arch part and R5, and settles R3 under docker except for the memory number and podman.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
