---
type: spike
title: Spike openobserve-logs/1
description: can Alloy v1.19.2 send loki.source.file entries to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token into named streams nomad and journal with labels as columns (otelcol.receiver.loki + otlphttp stream-name header vs loki.write to the Loki push endpoint), and does a fan-out loki.write leg keep delivering on 401 and with OpenObserve stopped?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:50:13+00:00'
slug: openobserve-logs
n: 1
outcome_written: true
---

# Spike openobserve-logs/1

can Alloy v1.19.2 send loki.source.file entries to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token into named streams nomad and journal with labels as columns (otelcol.receiver.loki + otlphttp stream-name header vs loki.write to the Loki push endpoint), and does a fan-out loki.write leg keep delivering on 401 and with OpenObserve stopped?

The command exited 0:

```
uv run --no-project python -u /tmp/claude-1000/spike-logs-r1/spike.py
```

## Outcome

Local docker only, invented lines (OpenObserve Enterprise v1.2.0 with OpenFGA, Alloy v1.19.2, two `loki.source.file` sources that stand in for the alloc files and journald). **`otelcol.receiver.loki` into one `otelcol.exporter.otlphttp` per stream works.** The exporter has `endpoint = ".../api/default"` (it appends `/v1/logs`), `headers = { "stream-name" = "nomad" | "journal" }` and `otelcol.auth.basic` with the root-minted `o2oi_` token as password. It landed 3 of 3 lines in each of the `nomad` and `journal` streams. Every Loki label became a top-level column (`host`, `task`, `alloc_id`, `stream`; `host`, `unit`, `nodename`, `level`), and the line arrived byte for byte in `body`. Extra columns came along: `job`, `filename`, `log_file_name`, `log_file_path`, `loki_attribute_labels`, `dropped_attributes_count`.
**`loki.write` to `/api/default/loki/api/v1/push` with `basic_auth` and the same token is accepted, but it ignores the `stream-name` header.** All 6 lines went to the `default` stream (labels as columns, line in `message`), so that path cannot name a stream per source.
Fan-out to a second `loki.write` (a sink Alloy): with a wrong `o2oi_` token both paths drop on 401 and the sink got 6 of 6. With OpenObserve stopped for 70 s the sink got 40 of 40 on both paths. After the restart OpenObserve held 40 of 40 from the otel path (the exporter's queue retried) but only 32 of 40 from `loki.write`, which dropped batches.
This settles R1: the otel path is the simplest that meets every condition. Limits: a few dozen lines, not 53 lines/s; journald was faked with a file source; the default sending queue was not tuned. In the first delivery phase the sink had not yet shown the otel config's 6 lines when checked. Later phases delivered every line to the sink, and that first gap was not rechecked.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-logs-r1/spike.py`, which the command used
