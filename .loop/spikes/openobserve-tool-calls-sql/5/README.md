---
type: spike
title: Spike openobserve-tool-calls-sql/5
description: On prod, how late do Bifrost chat spans with tool calls reach OpenObserve after their start (_o2_ingest_ts minus _timestamp), so the scheduled pipeline's delay misses none?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:52:39+00:00'
slug: openobserve-tool-calls-sql
n: 5
outcome_written: true
---

# Spike openobserve-tool-calls-sql/5

On prod, how late do Bifrost chat spans with tool calls reach OpenObserve after their start (_o2_ingest_ts minus _timestamp), so the scheduled pipeline's delay misses none?

The command exited 0:

```
eval "$(localstack env)" >/dev/null && /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/lag.sh 30
```

## Outcome

Settles risk 3 (late spans). Over all 1180 Bifrost chat spans with tool calls stored on prod (the oldest about 3 days back), the lag from span start to ingest (`_o2_ingest_ts - _timestamp`) is at most 81 s, p99 23 s, p99.9 56 s; every span falls under 240 s, none lacks an ingest time. The lag equals the span's duration plus a short export wait (max duration also 81 s).

The bound that matters is the longest a chat call can run: Bifrost's provider timeouts are 60 to 120 s with `max_retries: 2` (`deployments/applications/services/bifrost/config.json`), so one call can in theory take about 360 s before its span closes, past a 5 minute delay. A 10 minute delay covers that with room for the export batch, at the cost of tool rows showing up 10 minutes after the call instead of 5. The plan uses 10.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/lag.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/lag.sh`, which the command used
