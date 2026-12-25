---
type: spike
title: Spike openobserve-logs/6
description: does Alloy v1.19.2's planned OpenObserve leg (receiver.loki, batch 5s, otlphttp with stream-name, retry 15m, queue 1000) at 53 lines/s from 5 Alloys cost OpenObserve Enterprise v1.2.0 more memory/CPU than spike 2's direct _json load, and does a 10-minute OpenObserve outage lose any line?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:41:04+00:00'
slug: openobserve-logs
n: 6
outcome_written: true
---

# Spike openobserve-logs/6

does Alloy v1.19.2's planned OpenObserve leg (receiver.loki, batch 5s, otlphttp with stream-name, retry 15m, queue 1000) at 53 lines/s from 5 Alloys cost OpenObserve Enterprise v1.2.0 more memory/CPU than spike 2's direct _json load, and does a 10-minute OpenObserve outage lose any line?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-r24/r2_alloy.py
```

## Outcome

**R2 does not hold (exit 0): Alloy's batched OTLP costs OpenObserve no more than spike 2's direct `_json`, and a 10-minute outage lost no line.** Local docker, invented lines. Five Alloy v1.19.2 containers ran the planned leg (`otelcol.receiver.loki`, batch `timeout = "5s"`, otlphttp with `stream-name`, retry 15m, `queue_size = 1000`, o2oi_ token) and shared 52.6 lines/s, 60/40 nomad/journal, for 1,571 s: 8 min normal, 10 min with OpenObserve stopped, 8 min after the restart. OpenObserve Enterprise v1.2.0 ran with 1024m, no swap and the production env.
- Normal phase: **2.02 OTLP requests/s with 26.5 lines each**, the same request shape as spike 2's `_json` posts. docker stats median 341 MiB (spike 2: 315), VmRSS median 318, max 372. VmHWM stayed at its idle 401 MiB. CPU median 0.3% and max 5% of one core; spike 2 did not record CPU.
- Outage: the queues held at most 120 batches per exporter (1,200 across all 10), well under 1,000 each. After the restart Alloy flushed the 31,832 outage lines in about 20 s. VmHWM rose to 482 MiB and CPU peaked at 12.6%. Peak memory over the whole run was **635 MiB in docker stats and 498 MiB VmHWM**. **All 82,662 lines were found once each: 0 lost, 0 duplicates.** Alloy peaked at 202 MiB per container, no errors.
- Limits: no trace or metric load beside the logs, local disk, one run. The 10 exporters each queued only a fifth of the full rate, but the planned batching makes one batch per 5 s per exporter whatever the rate, so one node carrying all 53 lines/s also queues about 120 batches.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_alloy.py`: a copy of `/tmp/claude-1000/spike-logs-r24/r2_alloy.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-r24/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-r24/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-r24/common.py`, which the command used
