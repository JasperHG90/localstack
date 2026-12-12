---
type: spike
title: Spike openobserve-tool-calls-sql/2
description: 'With a span ingested: can the realtime tool_calls pipeline be switched to scheduled in place or only by delete then create, does POSTed start_at survive a later PUT, and does the SQL turn one chat span into one row per call?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:44:28+00:00'
slug: openobserve-tool-calls-sql
n: 2
outcome_written: false
---

# Spike openobserve-tool-calls-sql/2

With a span ingested: can the realtime tool_calls pipeline be switched to scheduled in place or only by delete then create, does POSTed start_at survive a later PUT, and does the SQL turn one chat span into one row per call?

The command exited 1:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py "$PWD" /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cutover.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py`, which the command used
- `files/rows.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql`, which the command used
