---
type: spike
title: Spike openobserve-alloy-traces/4
description: does Alloy v1.19.2 otelcol.exporter.otlphttp with otelcol.auth.basic land spans in OpenObserve v1.2.0's default traces stream (client.endpoint .../api/default vs traces_endpoint full path), and does a second exporter on the same batch processor keep delivering while OpenObserve is down or returns 401?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:08:26+00:00'
slug: openobserve-alloy-traces
n: 4
outcome_written: true
---

# Spike openobserve-alloy-traces/4

does Alloy v1.19.2 otelcol.exporter.otlphttp with otelcol.auth.basic land spans in OpenObserve v1.2.0's default traces stream (client.endpoint .../api/default vs traces_endpoint full path), and does a second exporter on the same batch processor keep delivering while OpenObserve is down or returns 401?

The command exited 0:

```
uv run --no-project python -u /tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r2/spike.py
```

## Outcome

Local docker only (OpenObserve v1.2.0 with root login on local disk, Alloy v1.19.2 mirroring alloy.hcl's receiver, batch, Tempo-shaped `otelcol.exporter.otlp` to a second Alloy sink). Both endpoint shapes work with `auth = otelcol.auth.basic.X.handler`: `client { endpoint = "http://openobserve:5080/api/default" }` (exporter appends `/v1/traces`) and `traces_endpoint = ".../api/default/v1/traces"` each landed 1 of 1 span in the `default` traces stream, found by trace_id via `_search?type=traces` SQL within seconds.
Fan-out holds: with a wrong password OpenObserve returns 401, Alloy logs "Permanent error ... 401", drops that batch (`dropped_items=1`), and the sink leg got 2 of 2 traces; with OpenObserve stopped, the otlphttp exporter retries in the background and the sink leg got 3 of 3. Settles risk 2. Limits: root login, not a non-root user (risk 1), a span count of 1 to 3 per case, and Alloy's default sending queue (not tuned).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-oo-r2/spike.py`, which the command used
