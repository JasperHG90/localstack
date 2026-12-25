---
type: spike
title: Spike openobserve-tool-calls-sql/4
description: Which time window does a new scheduled pipeline's first run read, with and without start_at, so the cutover from the realtime pipeline neither double counts nor reprocesses old spans?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:47:50+00:00'
slug: openobserve-tool-calls-sql
n: 4
outcome_written: true
---

# Spike openobserve-tool-calls-sql/4

Which time window does a new scheduled pipeline's first run read, with and without start_at, so the cutover from the realtime pipeline neither double counts nor reprocesses old spans?

The command exited 0:

```
f=/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_scheduler_handlers.rs; sed -n '6017,6073p' "$f"; grep -n 'trigger.data.is_empty(),' "$f"; sed -n '229,245p' /tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_derived_streams.rs
```

## Outcome

Settles risk 3, from the OpenObserve v1.2.0 scheduler source.

- A new interval pipeline's trigger first runs at creation time (`initial_derived_stream_run`), and every run reads up to its slot minus `delay`.
- Without `start_at`, the first window is one period ending at creation minus `delay`: with `delay: 5` and `period: 1`, it rereads spans from 5 to 6 minutes before the cutover, which the realtime pipeline already counted. That would double count.
- With `start_at`, every run while the trigger has no cursor (`trigger.data.is_empty()`) reads from `start_at`. A run whose window would end before it is skipped without writing a cursor, so the scheduled pipeline starts exactly at `start_at` once the delay has passed, then moves on from its cursor with no overlap.
- So the push sets `start_at` to the moment it deletes the realtime pipeline. Spans before it were counted by the realtime pipeline, spans after by the SQL. The one-off cost: a chat span that started before the cutover but arrived after it (up to the 284 s lag seen on prod) is counted by neither.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/src_core_src_alerts_scheduler_handlers.rs`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_scheduler_handlers.rs`, which the command used
- `files/src_core_src_alerts_derived_streams.rs`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_derived_streams.rs`, which the command used
