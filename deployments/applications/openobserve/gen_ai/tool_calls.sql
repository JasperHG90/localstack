-- One execute_tool row per tool call whose result went back to the model, the
-- only kind of span OpenObserve's Session view counts as a tool call. The
-- scheduled pipeline in tool_calls_pipeline.json runs this over each minute of
-- the default traces stream and writes the rows back into it.
--
-- The source is the request that sends results back: in a chat span's input
-- messages, the last assistant message's tool_calls and the role "tool"
-- messages after it. Older history is never read, so an earlier call adds no
-- row in each later turn, and a call whose result never went back gets none. A
-- caller that resends the same calls and results in another span gets a second
-- row (spike:openobserve-tool-call-payloads/6). The history can
-- run to 1 MB, so it is cut to that last assistant message with string
-- functions before anything is parsed; numbering the whole history ran
-- OpenObserve out of memory (spike:openobserve-tool-call-payloads/3).
--
-- A result pairs with its call by id. Claude Code's echoed call ids never
-- match its results' ids, so in a span where no id matches, the k-th result
-- pairs with the k-th call (spike:openobserve-tool-call-payloads/4).
--
-- The row carries the arguments and result twice: gen_ai_input_messages and
-- gen_ai_output_messages are what the v1.2.0 tool card prints, the
-- gen_ai_tool_call_* fields are what later versions read
-- (spike:openobserve-tool-call-payloads/1). It carries no tokens, cost or
-- model, so it adds nothing to a session's totals.
WITH tails AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name,
         cast_to_arr(concat('[', substr(gen_ai_input_messages,
           length(gen_ai_input_messages) - strpos(reverse(gen_ai_input_messages), reverse('{"role":"assistant"')) - 17))) AS msgs
  FROM "default"
  WHERE gen_ai_operation_name = 'chat'
    AND gen_ai_input_messages LIKE '%"tool_call_id"%'
    AND gen_ai_input_messages LIKE '%{"role":"assistant"%'
), calls AS (
  SELECT span_id, k, array_element(arr, k) AS call
  FROM (
    SELECT span_id, arr, unnest(range(CAST(1 AS BIGINT), CAST(array_length(arr) AS BIGINT) + 1)) AS k
    FROM (SELECT span_id, cast_to_arr(json_get_json(array_element(msgs, 1), 'tool_calls')) AS arr FROM tails)
    WHERE array_length(arr) > 0
  )
), indexed AS (
  SELECT _timestamp, trace_id, span_id, service_name, start_time, flags,
         gen_ai_conversation_id, gen_ai_agent_name, i, array_element(msgs, i) AS msg
  FROM (SELECT *, unnest(range(CAST(2 AS BIGINT), CAST(array_length(msgs) AS BIGINT) + 1)) AS i FROM tails)
), results AS (
  SELECT *, json_get_str(msg, 'tool_call_id') AS call_id,
         row_number() OVER (PARTITION BY span_id ORDER BY i) AS k
  FROM indexed WHERE json_get_str(msg, 'role') = 'tool'
), by_id AS (
  SELECT r._timestamp, r.trace_id, r.span_id, r.service_name, r.start_time, r.flags, r.gen_ai_conversation_id, r.gen_ai_agent_name, r.msg, r.call_id, r.k, c.call FROM results r
  JOIN calls c ON c.span_id = r.span_id AND json_get_str(c.call, 'id') = r.call_id
), id_spans AS (
  SELECT DISTINCT span_id AS matched_span FROM by_id
), by_position AS (
  SELECT r._timestamp, r.trace_id, r.span_id, r.service_name, r.start_time, r.flags, r.gen_ai_conversation_id, r.gen_ai_agent_name, r.msg, r.call_id, r.k, c.call FROM results r
  JOIN calls c ON c.span_id = r.span_id AND c.k = r.k
  LEFT JOIN id_spans s ON s.matched_span = r.span_id
  WHERE s.matched_span IS NULL
), pairs AS (
  SELECT *,
    coalesce(json_get_str(call, 'args'), json_get_str(call, 'arguments'),
             json_get_str(json_get_json(call, 'function'), 'arguments'), '') AS arguments,
    coalesce(json_get_str(msg, 'content'), json_get_json(msg, 'content'), '') AS result
  FROM (SELECT * FROM by_id UNION ALL SELECT * FROM by_position)
)
SELECT _timestamp, trace_id,
  substr(md5(concat(span_id, coalesce(call_id, ''), CAST(k AS VARCHAR))), 1, 16) AS span_id,
  span_id AS reference_parent_span_id,
  service_name,
  concat('execute_tool ', coalesce(nullif(json_get_str(call, 'name'), ''), 'tool')) AS operation_name,
  '1' AS span_kind, 'UNSET' AS span_status,
  start_time, start_time AS end_time, 0 AS duration, flags,
  '[]' AS events, '[]' AS links,
  'execute_tool' AS gen_ai_operation_name,
  coalesce(nullif(json_get_str(call, 'name'), ''), 'tool') AS gen_ai_tool_name,
  coalesce(call_id, '') AS gen_ai_tool_call_id,
  arguments AS gen_ai_tool_call_arguments,
  result AS gen_ai_tool_call_result,
  arguments AS gen_ai_input_messages,
  result AS gen_ai_output_messages,
  gen_ai_conversation_id, gen_ai_agent_name
FROM pairs
