WITH tails AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name,
         cast_to_arr(concat('[', substr(gen_ai_input_messages,
           length(gen_ai_input_messages) - strpos(reverse(gen_ai_input_messages), reverse('{"role":"assistant"')) - 17))) AS msgs
  FROM "default"
  WHERE gen_ai_operation_name = 'chat'
    AND gen_ai_input_messages LIKE '%"tool_call_id"%'
    AND gen_ai_input_messages LIKE '%{"role":"assistant"%'
), msgs AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name, unnest(msgs) AS msg
  FROM tails
), calls AS (
  SELECT span_id AS call_span, unnest(cast_to_arr(json_get_json(msg, 'tool_calls'))) AS call
  FROM msgs WHERE json_get_str(msg, 'role') = 'assistant'
), results AS (
  SELECT *, json_get_str(msg, 'tool_call_id') AS call_id
  FROM msgs WHERE json_get_str(msg, 'role') = 'tool'
), pairs AS (
  SELECT r.*, c.call,
    coalesce(json_get_str(c.call, 'args'), json_get_str(c.call, 'arguments'),
             json_get_str(json_get_json(c.call, 'function'), 'arguments'), '') AS arguments,
    coalesce(json_get_str(r.msg, 'content'), json_get_json(r.msg, 'content'), '') AS result
  FROM results r JOIN calls c ON c.call_span = r.span_id AND json_get_str(c.call, 'id') = r.call_id
)
SELECT _timestamp, trace_id,
  substr(md5(concat(span_id, call_id)), 1, 16) AS span_id,
  span_id AS reference_parent_span_id,
  service_name,
  concat('execute_tool ', coalesce(nullif(json_get_str(call, 'name'), ''), 'tool')) AS operation_name,
  '1' AS span_kind, 'UNSET' AS span_status,
  start_time, start_time AS end_time, 0 AS duration, flags,
  '[]' AS events, '[]' AS links,
  'execute_tool' AS gen_ai_operation_name,
  coalesce(nullif(json_get_str(call, 'name'), ''), 'tool') AS gen_ai_tool_name,
  call_id AS gen_ai_tool_call_id,
  arguments AS gen_ai_tool_call_arguments,
  result AS gen_ai_tool_call_result,
  arguments AS gen_ai_input_messages,
  result AS gen_ai_output_messages,
  gen_ai_conversation_id, gen_ai_agent_name
FROM pairs
