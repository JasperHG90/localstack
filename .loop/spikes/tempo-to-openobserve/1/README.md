---
type: spike
title: Spike tempo-to-openobserve/1
description: can OpenObserve v1.2.0 answer the five OpenViking Tempo panels (count by ov_retrieval.outcome, p95 duration by span name, avg keyword_hits and pg rows) as SQL time series over its traces stream?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T12:52:59+00:00'
slug: tempo-to-openobserve
n: 1
outcome_written: true
---

# Spike tempo-to-openobserve/1

can OpenObserve v1.2.0 answer the five OpenViking Tempo panels (count by ov_retrieval.outcome, p95 duration by span name, avg keyword_hits and pg rows) as SQL time series over its traces stream?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-tracesql/tracesql.py
```

## Outcome

On a local `openobserve/openobserve:v1.2.0`, 480 synthetic OTLP/HTTP JSON spans shaped like OpenViking's (120 traces over 2h) all came back. Each of the five panels came back as a 10-minute `histogram(_timestamp)` series from `/api/default/_search?type=traces` (stream `default`), and every bucket matched the generated values: both outcome counts, p95 duration per `ov_postgres.*` span name, and both averages.
- Span name is `operation_name`. `duration` is Int64 in microseconds. Dotted attributes become underscored columns: `ov_retrieval_outcome`, `ov_retrieval_keyword_hits`, `ov_postgres_rows`.
- Int attributes are stored as **Utf8**, so a bare `avg(ov_postgres_rows)` returns 400. `avg(CAST(col AS DOUBLE))` works. `approx_percentile_cont(duration, 0.95)` matched the exact p95 on this data.
- This rules out dropped, unrecognizable or unusable attributes and settles R1. Limits: synthetic spans in a fresh stream on one node. A stream whose schema was first inferred from other data was not tested, and neither was Grafana (R2).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tracesql.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-tracesql/tracesql.py`, which the command used
