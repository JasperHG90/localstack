#!/usr/bin/env bash
# usage: shapes.sh <agent> <days> <limit>. Prints message STRUCTURE only
# (roles, key names, value types, counts), never content.
set -euo pipefail
S=/tmp/claude-1000/s/982613833943/scratchpad/sqlspike/o2q.sh
agent=$1; days=$2; limit=$3
now=$(( $(date +%s) * 1000000 )); s=$(( now - days*86400*1000000 ))
$S search $s $now "SELECT gen_ai_input_messages AS m FROM \"default\" WHERE gen_ai_operation_name = 'chat' AND $( [ "$agent" = NULL ] && echo 'gen_ai_agent_name IS NULL' || echo "gen_ai_agent_name = '$agent'") AND gen_ai_input_messages LIKE '%tool%' ORDER BY _timestamp DESC LIMIT $limit" | jq -c '
  def shape: if type=="object" then (to_entries|map({key, value:(.value|shape)})|from_entries) elif type=="array" then (if length==0 then [] else [.[0]|shape] end) else type end;
  .[] | (.m | fromjson? // null) as $a
  | if ($a|type) != "array" then {not_array: ($a|type)} else
    ([range($a|length)] | map(select($a[.].role=="assistant")) | last) as $li
    | {n: ($a|length), last_assistant_at: $li,
       roles_after: ($a[($li // 0)+1:] | map(.role)),
       assistant_shape: (if $li then ($a[$li] | del(.content) | shape) else null end),
       assistant_content: (if $li then ($a[$li].content | shape) else null end),
       after_shapes: ($a[($li // 0)+1:] | map(shape) | unique),
       tool_ids_after: ($a[($li // 0)+1:] | map(.tool_call_id // ([.content[]? | .tool_use_id?] | first) // null) | length),
       calls_in_last: (if $li then ([$a[$li].tool_calls[]?] | length) else 0 end)}
    end'
