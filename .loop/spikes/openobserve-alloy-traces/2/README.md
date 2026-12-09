---
type: spike
title: Spike openobserve-alloy-traces/2
description: does Alloy v1.19.2 otelcol.exporter.otlphttp with otelcol.auth.basic land spans in OpenObserve v1.2.0's default traces stream (client.endpoint .../api/default vs traces_endpoint full path), and does a second exporter on the same batch processor keep delivering while OpenObserve is down or returns 401?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:08:28+00:00'
slug: openobserve-alloy-traces
n: 2
outcome_written: true
---

# Spike openobserve-alloy-traces/2

does Alloy v1.19.2 otelcol.exporter.otlphttp with otelcol.auth.basic land spans in OpenObserve v1.2.0's default traces stream (client.endpoint .../api/default vs traces_endpoint full path), and does a second exporter on the same batch processor keep delivering while OpenObserve is down or returns 401?

The command timed out:

```
uv run --no-project python /tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r2/spike.py
```

## Outcome

Broken run, not evidence: the sink Alloy refused to start because `otelcol.exporter.debug` is experimental in v1.19.2 and needs `--stability.level=experimental`, and stdout was buffered, so the run timed out at 400s with no output. Superseded by spike 4, which fixed both.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r2/spike.py`, which the command used
