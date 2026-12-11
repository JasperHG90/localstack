---
type: spike
title: Spike openobserve-databases-metrics/1
description: does renaming psycopg CLIENT spans' peer address 192.168.2.30 -> firebat make OpenObserve Enterprise v1.2.0's Databases Metrics host panels (CPU, memory, network, disk) match hostmetrics host.name=firebat, and keep Top queries and Slowest calls whole under one instance?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:51:55+00:00'
slug: openobserve-databases-metrics
n: 1
outcome_written: true
---

# Spike openobserve-databases-metrics/1

does renaming psycopg CLIENT spans' peer address 192.168.2.30 -> firebat make OpenObserve Enterprise v1.2.0's Databases Metrics host panels (CPU, memory, network, disk) match hostmetrics host.name=firebat, and keep Top queries and Slowest calls whole under one instance?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r2/r2_host_join.py
```

## Outcome

Exit 0: R2 does not hold. Ran on a local OpenObserve Enterprise v1.2.0 (production digest and env, minus S3, AWS and OpenFGA, telemetry off) with invented psycopg 0.61b0-shaped CLIENT spans and hostmetrics.
- **Field the host panels compare.** The v1.2.0 web chunk `MetricsPage.BzCuzpnb.js` (`Xt`) scopes every `system_*` panel with `host_name=~"<instance>(\..*)?"`. The instance is the span-derived `db_instance` (`o2_db_instance`, taken from `net.peer.name`), with a `:port` stripped and lowercased. It does not use `service.instance.id` or `host.ip`. Loopback and managed-cloud hosts get no matcher.
- **Rename joins.** 12 spans with `net.peer.name=firebat` made instance `firebat`. With its matcher, CPU (33%), memory, network and disk each returned 1 series, only `host_name=firebat`; a second host `spkotherhost` was left out. The `192.168.2.30` matcher returned 0 series on all four, which is today's empty tab.
- **Not split.** `/queries?instance=firebat` returned all 4 fingerprints and 12 calls, and `/samples?instance=firebat` returned all 12 calls. The 10 spans sent earlier with the IP stayed as a separate `192.168.2.30` row, which the plan already expects until retention drops them.
- Limits: one run, live tail only (no 900 s rollup), spans posted straight to OpenObserve, not through Alloy's OTTL. The spans carried `net.peer.name` and no `server.address`, so the rename has to rewrite `net.peer.name`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_host_join.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r2/r2_host_join.py`, which the command used
