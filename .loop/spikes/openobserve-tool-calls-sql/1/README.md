---
type: spike
title: Spike openobserve-tool-calls-sql/1
description: Can the push replace the realtime tool_calls pipeline and its 8 functions with a scheduled pipeline of the same name (in place, or delete then create), and does a POSTed start_at survive?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:43:50+00:00'
slug: openobserve-tool-calls-sql
n: 1
outcome_written: false
---

# Spike openobserve-tool-calls-sql/1

Can the push replace the realtime tool_calls pipeline and its 8 functions with a scheduled pipeline of the same name (in place, or delete then create), and does a POSTed start_at survive?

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
