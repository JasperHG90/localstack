---
type: eval
title: 'Eval: openobserve-tool-calls-sql'
description: 'Definition of done for openobserve-tool-calls-sql: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:54:55+00:00'
slug: openobserve-tool-calls-sql
signoff:
  signer: delegated:jasperginn@gmail.com/tool-calls-sql-builder
  hash: 68225aa47ca17c547758a7e0fae5cbe1d62ab1bd4382ac05df4d39fa63fcc67e
  at: '2026-12-12T19:54:55+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O2: deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json is one scheduled pipeline named tool_calls: a query node on the default org's traces running every minute over a one-minute period with a 10 minute delay, one edge to an output node writing the default traces stream, and no inline SQL (the push fills query_condition.sql from tool_calls.sql)
  Fails when: the source is not scheduled, the trigger is not period 1 / frequency 1 minutes / delay 10, the output is not the default traces stream, there is any other node or edge, or the file carries SQL text itself
- r2: O2: deployments/applications/openobserve/gen_ai/tool_calls.sql reads chat spans from the default stream, unnests the tool calls in gen_ai_output_messages only, and selects execute_tool rows carrying gen_ai_tool_name, gen_ai_tool_call_id, the chat span as reference_parent_span_id, trace id, session id and agent, without tokens, cost, model or messages
  Fails when: the SQL reads gen_ai_input_messages, does not limit itself to chat spans, a required output column is missing, or it selects a gen_ai_usage, model or messages column
- r3: O2: terraform_data.openobserve_genai_settings in services.tf passes tool_calls.sql and tool_calls_pipeline.json to scripts/openobserve_push_genai_settings.sh, on every apply after nomad_job.openobserve, and tool_call.vrl no longer exists
  Fails when: either file is not passed, the VRL file is still passed or still exists, or the resource no longer runs on timestamp() after nomad_job.openobserve
- r4: O2: against a fake OpenObserve, the push deletes a realtime pipeline named tool_calls, then every tool_call_<i> function, then POSTs the scheduled pipeline with the SQL from the file and start_at set to the cutover time; on a fresh org it POSTs once with start_at; it PUTs a stored scheduled pipeline that differs with its pipeline_id and version; it writes nothing when everything matches; it refuses with an error when two pipelines share the name; and it keeps the root password off command lines and output
  Fails when: the order differs, a function or the realtime pipeline survives, start_at is missing or not near the run time, the posted SQL differs from tool_calls.sql, a matching pipeline is rewritten, a duplicate name does not fail the run, or the password appears in argv, stdout or stderr
- r5: O2: the agent mapping and price push tests still pass against the shared fake, which now also answers DELETE on functions and pipelines
  Fails when: any test in tests/test_openobserve_agent_mapping.py fails
- r6: O2: on a local OpenObserve Enterprise at the production digest with invented Bifrost spans, tool_calls.sql gives one execute_tool row per call (a 2-call reply gives 2, a reply with none gives 0, a 10-call reply gives 10), each parented on its chat span with the session id and agent, a call with no name is named tool, two calls with no id get distinct span ids; and the pipeline the push would send is accepted (200) and stored so that the push's own field-by-field check finds nothing to change
  Fails when: a row count differs, a row has the wrong parent, session, agent or tool name, two rows share a span id, the server refuses the pipeline, or the stored pipeline differs from what the push sends
- r7: O3: .okf/components/openobserve.md and docs/reference/monitoring.md describe the scheduled SQL pipeline (no call cap, 10 minute delay, one-off cutover gap) instead of the 8 functions, a draft decision supersedes ADR 0059 without editing its body, and kmctl check passes
  Fails when: a page still describes 8 functions or a cap of 8, ADR 0059's body changed, no draft superseding decision exists, or kmctl check fails
- r8 (judgment): O1 live, after the apply: production holds exactly one pipeline named tool_calls, scheduled and enabled, and no tool_call_<i> function; new execute_tool rows appear in default for chat spans after the cutover; and over a window after the cutover, older than the delay, the stored execute_tool rows match one for one (by parent span and call id, with as many distinct span ids as rows) the calls tool_calls.sql finds in that window's chat spans; only counts are printed
  Fails when: the realtime pipeline or a function remains, the scheduled pipeline is missing or disabled, no new rows appear, a call the SQL finds has no stored row, or a call has more than one row
