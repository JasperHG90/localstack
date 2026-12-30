---
type: spike
title: Spike macbook-observability/1
description: Do node exporter, Alloy and the OpenTelemetry Collector run on the Intel Mac, and which metric names differ from Linux?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:05:38+00:00'
slug: macbook-observability
n: 1
outcome_written: true
---

# Spike macbook-observability/1

Do node exporter, Alloy and the OpenTelemetry Collector run on the Intel Mac, and which metric names differ from Linux?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/macobs.sh
```

## Outcome

All three run natively on the Intel Mac, from official builds whose checksums match the published ones: node exporter 1.13.1, Alloy 1.19.2 and the collector 0.166.0 (the last two are the cluster's versions).

- **Node exporter:** CPU, load, boot time, disk, filesystem and network have the Linux names. Memory does not: macOS gives `node_memory_total_bytes`, `internal`, `purgeable`, `wired` and `compressed`, and no `MemTotal` or `MemAvailable`. Five volumes share one disk and report the same size, so only `/` should be kept. It also reports the battery, with its serial number in `node_power_supply_info`.
- **Collector:** the six metrics of the Hosts page are all there.
- **Alloy:** the file source reads the logs under `/opt/nomad/data/alloc`. An earlier run of the same script read 1,736 lines; this one read 5, because Alloy had kept its positions. It used about 125 MB.
- Prometheus's node already reaches the Mac's Nomad metrics on 4646 (HTTP 200, checked apart from this run).
- **Not tried:** Alloy's journal source, which only exists for Linux, so the Mac's config leaves it out.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/macobs.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/macobs.sh`, which the command used
