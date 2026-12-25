---
type: spike
title: Spike openobserve-infra-views/4
description: does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:15:47+00:00'
slug: openobserve-infra-views
n: 4
outcome_written: true
---

# Spike openobserve-infra-views/4

does the OTel Collector contrib image (multi-arch digest, non-root, host network, / ro at /hostfs) with only the hostmetrics receiver report the host, create exactly six OpenObserve v1.2.0 metrics streams that fill the Hosts list, and stay small in RSS over 10 minutes?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Exit 1, 5/9 checks. Contrib collector 0.166.0 (index `sha256:3e18fe04...41ad7f`, same digest on ghcr and Docker Hub) ran under docker as uid 10001, host network, `/` ro at `/hostfs`. Podman is not installed here.
- **Passed:** the index lists linux/amd64 and linux/arm64. Interfaces matched the host. The Hosts list PromQL returned `{host_name=invented-node-02, os_type=linux}`. Per-metric `enabled: false` worked: no unread metric made a stream, and no resource or scope streams appeared. RSS settled at 48-64 MiB (median 55.5) after 2 min. Peak VmHWM was 201 MiB, in the first seconds.
- **Failed:** 5 streams, not 6. `system_filesystem_usage` never appeared, and the log showed no error. With the default `include_virtual_filesystems: false`, the filesystem scraper returned 0 points here, as uid 10001 and as root. The host's mounts are overlay `/` and a btrfs subvolume, so this may be specific to this sandbox.
- The memory check was wrong: summing used+free+buffered+cached does not give MemTotal in this version. The log check also caught the 3 alias deprecation warnings (`hostmetrics`, `otlphttp`, `basicauth`; use `host_metrics`, `otlp_http`, `basic_auth`).
Superseded by spike 6, which carries the fixed config.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
