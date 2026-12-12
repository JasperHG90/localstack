-- One execute_tool row per tool call in a Bifrost chat span's reply, the only
-- kind of span OpenObserve's Session view counts as a tool call. The
-- scheduled pipeline in tool_calls_pipeline.json runs this over each minute of
-- the default traces stream and writes the rows back into it. Only the reply
-- is read, never the history a later request resends, so each call counts
-- once. A row carries no tokens, cost, model or messages, so it adds nothing
-- to a session's totals. row_number gives calls with no id their own span id.
WITH replies AS (
  SELECT _timestamp, trace_id, span_id, service_name, end_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name,
         unnest(cast_to_arr(gen_ai_output_messages)) AS msg
  FROM "default"
  WHERE gen_ai_operation_name = 'chat' AND gen_ai_output_messages LIKE '%tool_calls%'
), calls AS (
  SELECT *, unnest(cast_to_arr(json_get_json(msg, 'tool_calls'))) AS call FROM replies
)
SELECT _timestamp, trace_id,
  substr(md5(concat(span_id, coalesce(json_get_str(call, 'id'), ''),
    CAST(row_number() OVER (PARTITION BY span_id) AS VARCHAR))), 1, 16) AS span_id,
  span_id AS reference_parent_span_id,
  service_name,
  concat('execute_tool ', coalesce(nullif(json_get_str(call, 'name'), ''), 'tool')) AS operation_name,
  '1' AS span_kind, 'UNSET' AS span_status,
  end_time AS start_time, end_time, 0 AS duration, flags,
  '[]' AS events, '[]' AS links,
  'execute_tool' AS gen_ai_operation_name,
  coalesce(nullif(json_get_str(call, 'name'), ''), 'tool') AS gen_ai_tool_name,
  coalesce(json_get_str(call, 'id'), '') AS gen_ai_tool_call_id,
  gen_ai_conversation_id, gen_ai_agent_name
FROM calls
