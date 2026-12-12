---
type: spike
title: Spike openobserve-tool-calls-sql/4
description: Which time window does a new scheduled pipeline's first run read, with and without start_at, so the cutover from the realtime pipeline neither double counts nor reprocesses old spans?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:47:39+00:00'
slug: openobserve-tool-calls-sql
n: 4
outcome_written: false
---

# Spike openobserve-tool-calls-sql/4

Which time window does a new scheduled pipeline's first run read, with and without start_at, so the cutover from the realtime pipeline neither double counts nor reprocesses old spans?

The command exited 0:

```
f=/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_scheduler_handlers.rs; sed -n '6017,6073p' "$f"; grep -n 'trigger.data.is_empty(),' "$f"; sed -n '229,245p' /tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_derived_streams.rs
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/src_core_src_alerts_scheduler_handlers.rs`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_scheduler_handlers.rs`, which the command used
- `files/src_core_src_alerts_derived_streams.rs`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sched-pipeline/src/src_core_src_alerts_derived_streams.rs`, which the command used
