WITH spans AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name,
         cast_to_arr(gen_ai_input_messages) AS msgs
  FROM "default"
  WHERE gen_ai_operation_name = 'chat' AND gen_ai_input_messages LIKE '%tool_call_id%'
), indexed AS (
  SELECT *, unnest(range(CAST(1 AS BIGINT), CAST(array_length(msgs) AS BIGINT) + 1)) AS i FROM spans
), roles AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name, i,
         array_element(msgs, i) AS msg,
         json_get_str(array_element(msgs, i), 'role') AS role
  FROM indexed
), last_call AS (
  SELECT span_id, max(i) AS at FROM roles WHERE role = 'assistant' GROUP BY span_id
), calls AS (
  SELECT r.span_id, unnest(cast_to_arr(json_get_json(r.msg, 'tool_calls'))) AS call
  FROM roles r JOIN last_call l ON r.span_id = l.span_id AND r.i = l.at
), results AS (
  SELECT r.*, json_get_str(r.msg, 'tool_call_id') AS call_id
  FROM roles r JOIN last_call l ON r.span_id = l.span_id AND r.i > l.at
  WHERE r.role = 'tool'
)
SELECT t._timestamp, t.trace_id,
  substr(md5(concat(t.span_id, t.call_id)), 1, 16) AS span_id,
  t.span_id AS reference_parent_span_id,
  t.service_name,
  concat('execute_tool ', coalesce(nullif(json_get_str(c.call, 'name'), ''), 'tool')) AS operation_name,
  '1' AS span_kind, 'UNSET' AS span_status,
  t.start_time, t.start_time AS end_time, 0 AS duration, t.flags,
  '[]' AS events, '[]' AS links,
  'execute_tool' AS gen_ai_operation_name,
  coalesce(nullif(json_get_str(c.call, 'name'), ''), 'tool') AS gen_ai_tool_name,
  t.call_id AS gen_ai_tool_call_id,
  coalesce(json_get_str(c.call, 'args'), json_get_str(c.call, 'arguments'), json_get_str(json_get_json(c.call, 'function'), 'arguments'), '') AS gen_ai_tool_call_arguments,
  coalesce(json_get_str(t.msg, 'content'), json_get_json(t.msg, 'content'), '') AS gen_ai_tool_call_result,
  coalesce(json_get_str(c.call, 'args'), json_get_str(c.call, 'arguments'), json_get_str(json_get_json(c.call, 'function'), 'arguments'), '') AS gen_ai_input_messages,
  coalesce(json_get_str(t.msg, 'content'), json_get_json(t.msg, 'content'), '') AS gen_ai_output_messages,
  t.gen_ai_conversation_id, t.gen_ai_agent_name
FROM results t JOIN calls c ON c.span_id = t.span_id AND json_get_str(c.call, 'id') = t.call_id
