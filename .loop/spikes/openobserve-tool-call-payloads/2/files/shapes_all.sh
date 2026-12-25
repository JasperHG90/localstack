#!/usr/bin/env bash
# Structure only, never content: for each agent sending tool results through
# Bifrost, the distinct shapes of the last assistant message and what follows it.
set -euo pipefail
D=/tmp/claude-1000/s/982613833943/scratchpad/sqlspike
S=$D/o2q.sh
now=$(( $(date +%s) * 1000000 ))
echo "chat spans with tool results in the last 7 days, by agent:"
$S search $(( now - 7*86400*1000000 )) $now "SELECT coalesce(gen_ai_agent_name, '(none)') AS agent, count(*) AS spans FROM \"default\" WHERE gen_ai_operation_name = 'chat' AND gen_ai_input_messages LIKE '%tool_call_id%' GROUP BY gen_ai_agent_name ORDER BY spans DESC"
for a in hermes jasper-laptop-cc NULL openobserve; do
  echo "== $a: shape counts over its 80 newest spans whose last assistant message calls tools"
  $D/shapes.sh "$a" 7 80 | jq -c 'select(.calls_in_last>0) | {assistant: .assistant_shape, after: .after_shapes, roles_after: (.roles_after|unique), calls: .calls_in_last, results_after: (.roles_after|map(select(.=="tool"))|length)}' | sort | uniq -c
done
