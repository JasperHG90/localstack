---
type: spike
title: Spike openobserve-infra-views/1
description: does Alloy v1.19.2 ship otelcol.receiver.hostmetrics and otelcol.receiver.postgresql, and at which --stability.level?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:35:28+00:00'
slug: openobserve-infra-views
n: 1
outcome_written: true
---

# Spike openobserve-infra-views/1

does Alloy v1.19.2 ship otelcol.receiver.hostmetrics and otelcol.receiver.postgresql, and at which --stability.level?

The command exited 1:

```
uv run python /tmp/claude-1000/spike-infra-r13/r1_receivers.py
```

## Outcome

**No: Alloy v1.19.2 has neither component, at any stability level (exit 1).** `otelcol.receiver.hostmetrics` and `otelcol.receiver.postgresql` both fail with "cannot find the definition of component name" at `generally-available`, `public-preview` and `experimental`. They are not registered at all, so no flag enables them.
- The separate OTel engine (`alloy otel`, which the CLI marks `[EXPERIMENTAL]`) lists `host_metrics` (contrib hostmetricsreceiver v0.158.0; an unrecorded `alloy otel components` run showed `metrics: Beta`). It has no `postgresql` receiver. The script's stability print grabbed the wrong line (`traces: Undefined`).
- The fallback works at the default (GA) level: `prometheus.exporter.unix` gave 269 `node_*` names, and `prometheus.exporter.postgres` gave 333 `pg_*` names against PostgreSQL 18.7, with a `pg_monitor` login role and `pg_up 1`.
This settles risk R1 as real. The plan needs `prometheus.exporter.unix` and `prometheus.exporter.postgres` (and pages that read `node_*` and `pg_*`), or a contrib collector. Limits: one arm64 docker host.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_receivers.py`: a copy of `/tmp/claude-1000/spike-infra-r13/r1_receivers.py`, which the command used
