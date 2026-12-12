---
type: spike
title: Spike openobserve-tool-calls-sql/1
description: Can the push replace the realtime tool_calls pipeline and its 8 functions with a scheduled pipeline of the same name (in place, or delete then create), and does a POSTed start_at survive?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:43:59+00:00'
slug: openobserve-tool-calls-sql
n: 1
outcome_written: true
---

# Spike openobserve-tool-calls-sql/1

Can the push replace the realtime tool_calls pipeline and its 8 functions with a scheduled pipeline of the same name (in place, or delete then create), and does a POSTed start_at survive?

The command exited 1:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py "$PWD" /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql
```

## Outcome

Partial answer, on a fresh local OpenObserve at the production digest.

- A function a pipeline uses cannot be deleted (409 naming the pipeline), so the push must delete the realtime pipeline before the `tool_call_<i>` functions.
- A scheduled pipeline cannot be POSTed while a realtime one holds the name `tool_calls` (400), so the name can be reused only after a delete.
- DELETE `/api/default/pipelines/{id}` and DELETE `/api/default/functions/{name}` both answer 200.
- Creating a scheduled pipeline test-runs its SQL first, and refuses (400) when the `default` traces stream has no schema yet. On a fresh org a span must be ingested first. The in-place PUT from realtime to scheduled failed for the same reason, so it stays open. Spike 2 reruns with a span ingested.

Does not settle the risk; spike 2 does.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cutover.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py`, which the command used
- `files/rows.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql`, which the command used
