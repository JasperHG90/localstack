---
type: verdict
title: 'Verdict: openobserve-tool-calls-sql plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-tool-calls-sql: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T19:51:18+00:00'
slug: openobserve-tool-calls-sql
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up. Spike 3 settles the cutover order (delete the pipeline, then the functions, then POST, and count same-name pipelines). Spike 4's scheduler source shows that a cutover-time `start_at` avoids double counting. A PUT keeps the trigger's cursor (`upsert_trigger` keeps the data), so later edits do not reread windows. Two things need fixing before build. First, the plan does not list the steady-state loss that a fixed 5 minute delay causes, and its evidence leaves 16 s of margin (p1). Second, the O2/O3 `needs` facts would let plan.split cut apart two changes that must ship together (p2).

## Checked

- Spikes 1 to 4: READMEs and the spike 4 stdout. Spike 3's route (DELETE the pipeline, then the functions, then POST with `start_at`) answers risk 1. Spike 4's `plan_derived_stream_run` and `initial_derived_stream_run` answer risk 2: the first runs skip until `start_at` falls inside a window, then the cursor takes over.
- `upsert_trigger` in the v1.2.0 excerpt keeps an existing trigger's data, so a PUT after a change does not reset the cursor. The push's "PUT on change" does not double count.
- The derived-stream write path: batch_execution sends rows to the internal gRPC ingest, which calls `traces::ingest_json`. That function sets `_timestamp` from the row (the chat span's `_timestamp`, which is its start time), stamps an ingest time and applies the agent mapping. It runs no realtime pipeline, which matches the author's prod research. The derived-stream query uses size -1, so no row cap applies.
- The SQL from the scratchpad (rows.sql) filters chat spans only, so execute_tool rows written back into `default` are not read again.
- The current push script, `tool_call.vrl`, `tool_calls_pipeline.json` and the `terraform_data.openobserve_genai_settings` arguments in services.tf.
- The 2.0 facts against the prose: problems, goals and touches match the prose. The O2/O3 `needs` do not (p2).

## Findings

- p1: A scheduled window closes at slot minus delay and never comes back. Spans are timed by their start time, so a chat span that arrives more than 5 minutes after it started loses its tool calls for good. The 284 s maximum came from a 3 h sample. This is a missing risk against G1 and needs either a spike over prod (the arrival lag of chat spans over full retention, using the ingest timestamp column) or an operator acceptance. r8 as written cannot see a miss.
- p2: The script's argument list and the provisioner's argument list must change together, and O3 deletes the VRL file the old script reads. O2 and O3 are one change, but both say `needs: none`.

## Notes

- If the POST fails after the deletes, nothing counts tool calls until the next apply. The rerun then takes the fresh-org path with a new `start_at`, and that gap is lost. This is acceptable, but the docs (O4) could say so.
- r8's "rows equal distinct gen_ai_tool_call_id" fails if two calls with no id fall in one window, because both carry `''`. Building will settle that row's wording.
