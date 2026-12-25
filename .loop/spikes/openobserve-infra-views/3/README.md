---
type: spike
title: Spike openobserve-infra-views/3
description: do host metrics scraped by Alloy v1.19.2 in a host-network container with / bound read-only at /hostfs describe the host (memory, filesystems, interfaces, name) rather than the container, and land in OpenObserve Enterprise v1.2.0 over OTLP/HTTP with an org ingestion token?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:41:34+00:00'
slug: openobserve-infra-views
n: 3
outcome_written: true
---

# Spike openobserve-infra-views/3

do host metrics scraped by Alloy v1.19.2 in a host-network container with / bound read-only at /hostfs describe the host (memory, filesystems, interfaces, name) rather than the container, and land in OpenObserve Enterprise v1.2.0 over OTLP/HTTP with an org ingestion token?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-infra-r13/r3_hostview.py
```

## Outcome

**Yes: with host networking and `/` bound read-only at `/hostfs`, Alloy reports the host, not its container (exit 0, 11/11 checks).** The receiver was `prometheus.exporter.unix` (`procfs_path=/hostfs/proc`, `sysfs_path=/hostfs/sys`, `rootfs_path=/hostfs`), because spike openobserve-infra-views/1 found no `otelcol.receiver.hostmetrics`. Its metrics went through `otelcol.receiver.prometheus` to `otelcol.exporter.otlphttp` (`.../api/default`, basic auth `alloy` plus an `o2oi_` org ingestion token).
- With `--net=host` and no `--pid=host` (what the podman job uses today), and again with `--pid=host`, the results matched the host. MemTotal was exactly equal (16808411136). The interface list was equal, setting aside veth and br- devices that come and go. The sizes of `/` and `/var/lib/docker` were within 1% of the host's `df`. `node_uname_info` nodename was the host's. So `--pid=host` is not needed.
- In the control run (bridge network, no bind), MemTotal still matched, but interfaces were eth0/lo/tunnels only, 4 mounts instead of 13, and nodename was the container id.
- OpenObserve Enterprise v1.2.0 (no OpenFGA, no licence) created **275 metrics streams**, one per metric. Each name is lowercased (`node_memory_memtotal_bytes`). Each row has `host_name` (from a `otelcol.processor.transform` resource `set(attributes["host.name"], sys.env("NODE_NAME"))`, giving `invented-node-01`), `service_name=integrations/unix` and `service_instance_id`=nodename.
Limits and traps:
- The docker host here is a dind devcontainer, not a VM, so `/` is overlay. Docker's default `fs_types_exclude` drops overlay, so the run overrode it. On real nodes `/` is ext4/xfs, so this does not apply.
- `,rslave` was refused because `/` is not a shared mount here. Production hosts under systemd should accept it.
- A virtiofs mount reported a bogus size (both sides read statfs, with different block fields).
- The diskstats udev error on `/run` is harmless.
- `scrape_interval` must be at least 10s (the default timeout) or the config fails to load.
- Podman was not tested. Rootful podman with `network_mode=host` should behave the same. Rootless podman would see only its user namespace's view of some `/proc` and `/sys` files.
This settles risk R3 for docker. Podman is untested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3_hostview.py`: a copy of `/tmp/claude-1000/spike-infra-r13/r3_hostview.py`, which the command used
