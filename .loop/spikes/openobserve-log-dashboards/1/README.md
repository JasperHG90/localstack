---
type: spike
title: Spike openobserve-log-dashboards/1
description: with Alloy v1.19.2's real loki.source.journal and alloy.hcl's journal and nomad_alloc relabels sent via otelcol.receiver.loki to OpenObserve Enterprise v1.2.0, which columns land in streams nomad and journal, and which are empty for some rows?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:47:00+00:00'
slug: openobserve-log-dashboards
n: 1
outcome_written: true
---

# Spike openobserve-log-dashboards/1

with Alloy v1.19.2's real loki.source.journal and alloy.hcl's journal and nomad_alloc relabels sent via otelcol.receiver.loki to OpenObserve Enterprise v1.2.0, which columns land in streams nomad and journal, and which are empty for some rows?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/r1_columns.py
```

## Outcome

**R1 does not hold (exit 0): the real `loki.source.journal` and the `nomad_alloc` file source give every planned column.** Local docker, invented data. Two Alloy v1.19.2 containers (node1, node2) ran the journald and Nomad sections cut verbatim from `alloy.hcl` at HEAD (only `forward_to` and the node-name template swapped) into `otelcol.receiver.loki` -> batch -> otlphttp `stream-name` nomad/journal on OpenObserve Enterprise v1.2.0. The journal was a real file written by `systemd-journal-remote` with `_SYSTEMD_UNIT`, `_HOSTNAME` and `PRIORITY`. All 240 nomad and 120 journal rows arrived.
- `nomad`: `_timestamp, alloc_id, body, dropped_attributes_count, filename, host, job, log_file_name, log_file_path, loki_attribute_labels, stream, task`. host, task, alloc_id, stream and body were filled in every row. `job` = `nomad`.
- `journal`: `_timestamp, body, dropped_attributes_count, host, job, level, loki_attribute_labels, nodename, unit`. `unit` is empty (null) for the 24 entries without `_SYSTEMD_UNIT` (kernel-style lines), and `level` is null for the 10 without `PRIORITY`. host, nodename and body were always filled. The `level` values are journald keywords: `error` (3), `warning` (4), `info` (6), `debug` (7). `nodename` is journald's `_HOSTNAME`, and `host` is the Nomad node name.
- Surprise: in `journal`, `job` is `loki.source.journal.journal` (the component id), not the `job = "journald"` set in `labels`. A panel must not filter on `job = 'journald'`.
- `_timestamp` comes from journald: 1,152 s apart for entries written 1,150 s apart. For nomad it is the time Alloy read the line.
- This settles R1. Limit: one run, two nodes, 360 lines.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_columns.py`: a copy of `/tmp/claude-1000/spike-logviews/r1_columns.py`, which the command used
- `files/seed.py`: a copy of `/tmp/claude-1000/spike-logviews/seed.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
