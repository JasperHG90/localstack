---
type: spike
title: Spike openobserve-enterprise/7
description: with no license key, what does OpenObserve Enterprise v1.2.0 send home (telemetry heartbeat, license/usage reporting, other fetches), to which hosts, how often, and is it more than the EULA's "ingestion metrics, cluster ID, and business contact info"? (vs the OSS image)
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T05:34:58+00:00'
slug: openobserve-enterprise
n: 7
outcome_written: true
---

# Spike openobserve-enterprise/7

with no license key, what does OpenObserve Enterprise v1.2.0 send home (telemetry heartbeat, license/usage reporting, other fetches), to which hosts, how often, and is it more than the EULA's "ingestion metrics, cluster ID, and business contact info"? (vs the OSS image)

The command exited 1:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/spike.py
```

## Outcome

**The risk is real (exit 1): the telemetry carries host and usage-shape data beyond "ingestion metrics, cluster ID, and business contact info".** Run with no egress: dnsmasq sent every name to a catcher, and `ZO_TELEMETRY_URL` / `O2_LICENSE_SERVER_URL` pointed at it over plain http.

- One destination reports: `POST {ZO_TELEMETRY_URL}/v1/track` (default `https://e1.zinclabs.dev`), Segment format, Basic auth `installation_id:` (`userId` is the same id). Events: "Starting server" at boot, "heartbeat" every `ZO_TELEMETRY_HEARTBEAT` s (default 1800, from the querier only), "Server stopped" on shutdown.
- Fields (OSS `src/common/src/meta/telemetry.rs` at v1.2.0, matched field for field by the capture): start sends `host_name` (the container hostname), `os`, `os_release`, `cpu_count`, `total_memory`, `free_memory`, `time_zone`, `meta_store`, `cluster_coordinator`, `zo_version`, `deployment_type`. Heartbeat and stop add `num_org`, `num_users`, `num_streams`, `num_logs_streams`, `num_metrics_streams`, `num_dashboards`, `num_query_functions`, `real_time_alerts`, `scheduled_alerts`, `is_local_mode`, `local_mode_storage`, and stream sizes in MB (total, compressed, logs, metrics, traces).
- Not sent: the root or user emails, names, stream or service names, span or log content, the license key. The source IP is visible only as the connection's own address.
- No license or usage-report call in 200 s with no key: zero hits on the redirected license URL, no `license.openobserve.ai` lookup, and the log says "doing local license limit checks". `/api/license` stayed `blocks: []` with `search_allowed: true`.
- Other GETs (no report body): `geoip.zinclabs.dev` (GeoLite mmdb) and `raw.githubusercontent.com/openobserve/sdr_patterns` (6 JSON files in enterprise, only `llm_pricing.json` in OSS). With all of these unreachable, ingest and search still worked and only error lines were logged.
- The OSS image sends the same events to the same host with `deployment_type: open_source`. The telemetry is not enterprise-only. Limits: one 200 s run with a 45 s heartbeat; a keyed install's usage reporting (`/public/v1/usage` in the binary) was not exercised.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/spike.py`, which the command used
- `files/client.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/client.py`, which the command used
- `files/catcher.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent-telemetry/catcher.py`, which the command used
