---
type: spike
title: Spike tempo-to-openobserve/2
description: Can Grafana 11.5.2 load and provision OpenObserve's datasource plugin and chart a SQL time-bucket aggregate over a traces stream, and can Grafana alert through it?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:58:25+00:00'
slug: tempo-to-openobserve
n: 2
outcome_written: true
---

# Spike tempo-to-openobserve/2

Can Grafana 11.5.2 load and provision OpenObserve's datasource plugin and chart a SQL time-bucket aggregate over a traces stream, and can Grafana alert through it?

The command exited 1:

```
uv run python -I /tmp/claude-1000/s/257606435861/scratchpad/spike-grafana/spike_grafana_oo.py
```

## Outcome

Risk R2 holds, for traces. The plugin installs and provisions. Then it cannot read a traces stream, and Grafana cannot alert through it.
- **Installs and provisions:** the plugin (id `openobserve`, v1.0.0, tarball `zo_gp.tar.gz` from OpenObserve's S3 bucket, with no GitHub release and no catalog entry) loads on Grafana 11.5.2 as `signature: unsigned` once `GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS=openobserve` is set, after the unpacked folder is copied into `/var/lib/grafana/plugins/openobserve`. A datasources YAML with `basicAuth` provisions it read-only (200). `GF_INSTALL_PLUGINS=<url>;openobserve` fails with "zip: not a valid zip file" because the release is a tar.gz, so the grafana job would need a Nomad `artifact` that unpacks it into a plugins path.
- **Cannot reach traces:** the plugin hardcodes `type=logs` in `_search`, `_search_partition` and the stream list (source `datasource.ts`, `services/streams.ts`, and the shipped `module.js`). Through Grafana's proxy, the request the plugin sends returns 400 "Search stream not found: default" for the traces stream. Its stream picker lists 0 streams. Run straight against OpenObserve with `type=traces`, the same SQL (`histogram(_timestamp,'5 minute')`, count, `avg(CAST(ov_postgres_rows AS BIGINT))`, p95 `duration`) returns time-bucketed `zo_sql_key` rows. The data and the SQL work; the plugin is the gap. OpenObserve stored the int attribute as a string, so it needs a CAST.
- **No alerting:** plugin.json has no `backend` and no `alerting` flag, and `/api/ds/query` returns 500 "Plugin unavailable". The plugin runs only in the browser, so no Grafana alert rule can query it.
- Limits: ran on local docker with 30 synthetic spans. The browser-side frame building was not run. A patched plugin, or a different route such as Grafana's Infinity datasource against `_search?type=traces`, was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_grafana_oo.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-grafana/spike_grafana_oo.py`, which the command used
