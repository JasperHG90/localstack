---
type: eval
title: 'Eval: openobserve-tool-call-payloads'
description: 'Definition of done for openobserve-tool-call-payloads: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:51:55+00:00'
slug: openobserve-tool-call-payloads
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: 5192cb74a541661acea040c5366bdf1cbc728f8de1e0c0de48d6c24c7474eab7
  at: '2026-12-12T21:51:55+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O2: deployments/applications/openobserve/gen_ai/tool_calls.sql reads chat spans' gen_ai_input_messages, cuts them to the last assistant message with string functions (strpos on reverse) before any cast_to_arr or unnest of the history, never reads gen_ai_output_messages of the chat span, and selects execute_tool rows with gen_ai_tool_name, gen_ai_tool_call_id, gen_ai_tool_call_arguments, gen_ai_tool_call_result, gen_ai_input_messages, gen_ai_output_messages, the chat span as reference_parent_span_id, trace id, session id and agent, without tokens, cost or model
  Fails when: the SQL parses or unnests the whole gen_ai_input_messages, reads the chat span's output messages, misses one of those output columns, or selects a gen_ai_usage or model column
- r2: O2: the pipeline file is still one scheduled query (period 1, frequency 1 minute, delay 10) into the default traces stream with no inline SQL, and the push and Terraform tests still pass
  Fails when: any pipeline_file, terraform or push test in tests/test_openobserve_tool_calls.py, or any test in tests/test_openobserve_agent_mapping.py, fails
- r3: O2: on a local OpenObserve at the production digest with invented Bifrost chat spans, tool_calls.sql gives one row per result after the last assistant message: paired by id when ids match (even with results out of order), by position when no id matches, none for an older answered call in the history, none for a call with no result, a trailing user message ignored, and a 1 MB history handled; each row carries the call's arguments and the result in both field sets, its name, the result's tool_call_id, the chat span as parent and the session and agent; and the pipeline the push sends is stored as sent
  Fails when: a row count, pairing, argument, result, name, id, parent, session or agent differs from the invented input, two rows share a span id, or the stored pipeline differs from what the push sends
- r4: O3: .okf/components/openobserve.md and docs/reference/monitoring.md say the tool rows come from the request that sends results back, carry arguments and result, cover only calls whose result went back to the model, and pair by id or position; draft ADR 0061 says the same and stays a draft; kmctl check passes
  Fails when: a page still says rows come from the reply or carry no arguments, ADR 0061 is accepted or still describes reply-based rows, or kmctl check fails
- r5 (judgment): O1 live, after the apply and the 10 minute delay: production's tool_calls pipeline runs the new SQL (PUT in place, same pipeline id); for a real Hermes session with tool calls after the switch, the stored execute_tool rows equal the pairs the SQL finds, no call id appears in more than one row of the session, and every row has non-empty gen_ai_tool_call_arguments, gen_ai_tool_call_result, gen_ai_input_messages and gen_ai_output_messages; OpenObserve's memory stays well under its limit with no restart for 30 minutes after the apply; only counts are printed
  Fails when: the pipeline id changed or the old SQL runs, a pair is missing, a call id appears twice in the session, a row has an empty payload field, or OpenObserve restarts or nears its memory limit
