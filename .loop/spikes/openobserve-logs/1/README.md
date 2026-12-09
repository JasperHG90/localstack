---
type: spike
title: Spike openobserve-logs/1
description: can Alloy v1.19.2 send loki.source.file entries to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token into named streams nomad and journal with labels as columns (otelcol.receiver.loki + otlphttp stream-name header vs loki.write to the Loki push endpoint), and does a fan-out loki.write leg keep delivering on 401 and with OpenObserve stopped?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:49:53+00:00'
slug: openobserve-logs
n: 1
outcome_written: false
---

# Spike openobserve-logs/1

can Alloy v1.19.2 send loki.source.file entries to OpenObserve Enterprise v1.2.0 with an o2oi_ ingestion token into named streams nomad and journal with labels as columns (otelcol.receiver.loki + otlphttp stream-name header vs loki.write to the Loki push endpoint), and does a fan-out loki.write leg keep delivering on 401 and with OpenObserve stopped?

The command exited 0:

```
uv run --no-project python -u /tmp/claude-1000/spike-logs-r1/spike.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/spike-logs-r1/spike.py`, which the command used
