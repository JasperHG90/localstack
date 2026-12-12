---
type: eval
title: 'Eval: openobserve-tool-calls'
description: 'Definition of done for openobserve-tool-calls: 8 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T11:02:49+00:00'
slug: openobserve-tool-calls
signoff:
  signer: delegated:jasperginn@gmail.com/openobserve-tool-calls-agent
  hash: 7073e120aa573900f895ddcd7568f63a3c0e2306b92e8ff852513a3d547d1c40
  at: '2026-12-12T11:02:49+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json is one realtime pipeline named tool_calls whose input and output are the default traces stream, with a direct input-to-output edge, a condition on gen_ai_output_messages containing tool_calls feeding functions tool_call_0..tool_call_7 (contiguous indexes), each feeding a condition gen_ai_operation_name = execute_tool that feeds the output, and no other path
  Fails when: the source or destination is not the default traces stream, the direct edge is missing, a function is not between the two conditions, indexes have a gap or the count is not 8, or any other node or edge exists
- r2: O1: deployments/applications/openobserve/gen_ai/tool_call.vrl holds the index placeholder once, reads the calls from gen_ai_output_messages only, and builds a row with gen_ai_operation_name execute_tool, gen_ai_tool_name, gen_ai_tool_call_id, the chat span as reference_parent_span_id, the session id and the agent, without copying tokens, cost, model or messages
  Fails when: the placeholder is missing or repeated, the function reads gen_ai_input_messages, or the built row lacks one of those fields or carries a gen_ai_usage, gen_ai_request_model, gen_ai_response_model, gen_ai_input_messages or gen_ai_output_messages key
- r3: O1: terraform_data.openobserve_genai_settings in services.tf passes the VRL file and the pipeline file to scripts/openobserve_push_genai_settings.sh, still on every apply after nomad_job.openobserve
  Fails when: either file is not passed, or the resource no longer runs on timestamp() after nomad_job.openobserve
- r4: O1: against a fake OpenObserve, the push script creates each missing function tool_call_<i> with the placeholder replaced by i before it creates the pipeline, PUTs /functions/<name> for one whose text differs, POSTs a missing pipeline, PUTs a stored pipeline that differs with its pipeline_id and version, sends no write when everything matches, and keeps the root password off command lines and output
  Fails when: a function or the pipeline is not created, the pipeline is created before its functions, a differing one is not updated or is created twice, a matching one is rewritten, or the password appears in argv, stdout or stderr
- r5: O1: the agent mapping and price push tests still pass against the fake that now also answers the functions and pipelines APIs
  Fails when: any test in tests/test_openobserve_agent_mapping.py fails
- r6: O1: the function and pipeline files from git, loaded into a local OpenObserve Enterprise v1.2.0 at the production digest, turn invented Bifrost spans into one execute_tool row per call (a 2-call reply gives 2, a reply with none gives 0, a 10-call reply gives 8), parented on the chat span with the session id, keep every original span once with tokens unchanged, and the session's traces hold the rows the Session view counts
  Fails when: the row counts differ, a row has the wrong parent, session or tool name, an original span is lost or doubled, tokens change, or the session's trace count changes
- r7: O2: docs/reference/monitoring.md and .okf/components/openobserve.md say what the tool count means (tools the model asked for, one per call, at most 8 per reply, only new spans) and how to check it, and kmctl check passes
  Fails when: a page misses one of those facts, states a tool runs when it was only requested, or kmctl check fails
- r8 (judgment): Live, after the apply: GET /api/default/pipelines on production lists tool_calls enabled with 8 functions, and a new Hermes (or replayed) session whose model asked for tools has execute_tool rows in its traces, so its Session view tool count is above 0; no client content is printed
  Fails when: the pipeline or a function is missing, or the new session's traces hold no execute_tool row
