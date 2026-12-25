---
type: spike
title: Spike openobserve-tool-calls-sql/3
description: 'With an LLM chat span ingested: how does the push switch tool_calls from realtime to scheduled (in place, or delete then create), are scheduled names unique, does POSTed start_at survive a later PUT, and does the SQL give one row per call?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:47:29+00:00'
slug: openobserve-tool-calls-sql
n: 3
outcome_written: true
---

# Spike openobserve-tool-calls-sql/3

With an LLM chat span ingested: how does the push switch tool_calls from realtime to scheduled (in place, or delete then create), are scheduled names unique, does POSTed start_at survive a later PUT, and does the SQL give one row per call?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py "$PWD" /tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql
```

## Outcome

Settles risks 1 and 2, on a local OpenObserve at the production digest with an invented chat span ingested.

- A function a pipeline uses cannot be deleted (409), so the push deletes the realtime pipeline first, then the `tool_call_<i>` functions (each DELETE answers 200).
- A realtime pipeline blocks a scheduled one of the same name, but a PUT can switch it in place (200), and a POST of a scheduled pipeline with a taken name also succeeds: two pipelines named `tool_calls` result. Names do not protect against duplicates, so the push must count the pipelines with its name and refuse more than one.
- Chosen route: delete the realtime pipeline and its functions, then POST the scheduled one. It answers 200, is enabled, keeps `delay: 5` and the POSTed `start_at` exactly. One pipeline and no functions remain.
- A later PUT drops `start_at` (GET shows none), which matters only before the first run: the scheduler reads `start_at` only while the trigger has no cursor (`plan_derived_stream_run` in the v1.2.0 source excerpt).
- Creating a scheduled pipeline test-runs its SQL and refuses when the source stream has no schema (spike 1), so the docker test must ingest a span first.
- The single SQL query here ran 8 s after ingest and returned no rows; a retrying scratch run returned the two expected rows. The docker test must poll.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cutover.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/cutover.py`, which the command used
- `files/rows.sql`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/rows.sql`, which the command used
