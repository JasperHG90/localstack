---
type: spike
title: Spike openobserve-tool-calls-sql/2
description: 'With a span ingested: can the realtime tool_calls pipeline be switched to scheduled in place or only by delete then create, does POSTed start_at survive a later PUT, and does the SQL turn one chat span into one row per call?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:47:25+00:00'
slug: openobserve-tool-calls-sql
n: 2
outcome_written: true
---

# Spike openobserve-tool-calls-sql/2

With a span ingested: can the realtime tool_calls pipeline be switched to scheduled in place or only by delete then create, does POSTed start_at survive a later PUT, and does the SQL turn one chat span into one row per call?

The command exited 1:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py "$PWD" /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql
```

## Outcome

Superseded by spike 3. The invented span carried no `gen_ai.request.model`, and OpenObserve v1.2.0 drops `gen_ai_output_messages` from a span it does not treat as an LLM span, so the SQL found no rows. A scratch rerun with the model attribute stored the messages and the SQL returned one row per call. It also showed the in-place PUT from realtime to scheduled answers 200 and that a second POST of the same name then succeeds, which spike 3 records cleanly. Settles nothing by itself.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cutover.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py`, which the command used
- `files/rows.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql`, which the command used
