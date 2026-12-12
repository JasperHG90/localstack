WITH m AS (
  SELECT _timestamp, trace_id, span_id, service_name, end_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name,
         unnest(cast_to_arr(gen_ai_output_messages)) AS msg
  FROM "default"
  WHERE gen_ai_operation_name = 'chat' AND gen_ai_output_messages LIKE '%tool_calls%'
), c AS (
  SELECT *, unnest(cast_to_arr(json_get_json(msg, 'tool_calls'))) AS call FROM m
)
SELECT _timestamp, trace_id,
  substr(md5(concat(span_id, coalesce(json_get_str(call, 'id'), ''))), 1, 16) AS span_id,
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
FROM c
