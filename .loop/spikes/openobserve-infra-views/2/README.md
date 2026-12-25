---
type: spike
title: Spike openobserve-infra-views/2
description: can OpenObserve Enterprise v1.2.0's Infra > Hosts and Databases pages be filled from OTel hostmetrics and postgresql receiver metrics alone, with no traces, eBPF or pg_stat_statements?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:37:44+00:00'
slug: openobserve-infra-views
n: 2
outcome_written: true
---

# Spike openobserve-infra-views/2

can OpenObserve Enterprise v1.2.0's Infra > Hosts and Databases pages be filled from OTel hostmetrics and postgresql receiver metrics alone, with no traces, eBPF or pg_stat_statements?

The command exited 1:

```
uv run python -I /tmp/claude-1000/spike-infra-r2/r2_infra_pages.py
```

## Outcome

Exit 1: the risk is real for Databases, not for Hosts. Read from the v1.2.0 web chunks, then checked on a local O2 Enterprise v1.2.0 with invented OTLP metrics.
- **Hosts works from hostmetrics alone.** The list is PromQL `count by (host_name, os_type, k8s_node_name)(last_over_time(system_cpu_load_average_15m[10m]))`, and the CPU, memory, disk and load columns read `system_cpu_time{state,cpu}`, `system_memory_usage/utilization{state}` and `system_filesystem_usage{state,device,mountpoint}`. Detection needs at least 2 of `system_cpu_time`, `system_memory_usage`, `system_filesystem_usage` and `system_network_io`. The live run returned the host with `os_type=linux`, CPU 16.7% and disk 30%. It needs resource attributes `host.name` and `os.type`. Only the optional Dependencies view needs eBPF (`obi_network_flow_bytes`).
- **Databases does not.** Its rows come from `/db_monitoring/databases`, which aggregates database client spans. The empty-state checks are "Database monitoring is switched on" (ZO_DB_MONITORING_ENABLED), "Your traces are arriving", "You have access to this data", and either "We've finished counting this range" or "Your traces mention a database". The live run, with 7 `postgresql_*` streams and no traces, returned 0 rows from databases, instances and instance_metrics. The `postgresql_*` metrics (backends, connection_max, replication_data_delay, blks_hit/read, deadlocks) only add detail to rows that traces create. The page matches them on `service_instance_id` against the span's server address. Server queries and samples come from a separate `_o2_dbm_server` capture, which is off by default.
- Limits: one host, a single run. `/config` did not expose `database_monitoring_enabled`, so whether the "switched on" check passes was not seen.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_infra_pages.py`: a copy of `/tmp/claude-1000/spike-infra-r2/r2_infra_pages.py`, which the command used
