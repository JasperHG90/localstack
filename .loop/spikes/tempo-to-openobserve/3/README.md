---
type: spike
title: Spike tempo-to-openobserve/3
description: Can Grafana 11.5.2 chart and alert on an OpenObserve traces SQL aggregate through the signed Infinity datasource (POST _search?type=traces, backend parser), provisioned with basic auth?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T13:00:43+00:00'
slug: tempo-to-openobserve
n: 3
outcome_written: true
---

# Spike tempo-to-openobserve/3

Can Grafana 11.5.2 chart and alert on an OpenObserve traces SQL aggregate through the signed Infinity datasource (POST _search?type=traces, backend parser), provisioned with basic auth?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-infinity/spike_infinity.py
```

## Outcome

Through the signed Infinity datasource, Grafana 11.5.2 charts and alerts on an OpenObserve traces aggregate. That route settles R2.
- **Install and provision:** `GF_INSTALL_PLUGINS="yesoreyeram-infinity-datasource 3.7.1"` installs it (`signature: valid`, `signatureType: grafana`). 3.7.1 is the newest release whose `grafanaDependency` (>=10.4.8) admits 11.5.2, because 3.7.2 and later need >=11.6. A datasources YAML with `basicAuth: true`, `basicAuthUser`, `jsonData.auth_method: basicAuth` and `secureJsonData.basicAuthPassword` provisions it read-only, and `secureJsonFields.basicAuthPassword` is true.
- **Allow-list required:** without `jsonData.allowedHosts`, queries and the health check return 403 "requested URL not allowed". With `allowedHosts: [http://<o2-host>:5080]`, the health check is OK.
- **Time series:** a `parser: backend`, `format: timeseries` query POSTs a raw JSON body to `/api/default/_search?type=traces` with `"start_time": ${__from}000, "end_time": ${__to}000`, and the backend expands the macros. `root_selector: hits` with columns `t` (timestamp) and `n` (number) reads `histogram(_timestamp,'10 minute') AS t, count(*) AS n ... GROUP BY t`. `/api/ds/query` returned a time+number frame whose 12 buckets matched the 60 ingested spans exactly, so OpenObserve's zone-less bucket strings parse as UTC.
- **Alerting:** `/api/v1/eval` (A, then reduce sum, then threshold >0) returned B=60 and C=1. A file-provisioned rule on the same query reached `firing` with health `ok`.
- Limits: one count query on synthetic spans, one node, and admin basic auth to OpenObserve. Percentile and CAST queries ran only directly against OpenObserve (spike /1), not through Infinity. Telegram delivery was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_infinity.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-infinity/spike_infinity.py`, which the command used
