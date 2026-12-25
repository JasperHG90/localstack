#!/usr/bin/env bash
# Export the last 7 days of chat spans that carry tool results from prod, plain SELECT, paged.
# Output holds client content: scratchpad only, never the repo.
set -euo pipefail
umask 077
out=/tmp/claude-1000/s/982613833943/scratchpad/export/week-tool-results.jsonl
: >"$out"
dir=$(mktemp -d); sock=$dir/o2.sock; ctl=$dir/ctl
key=/home/vscode/workspace/.ssh/id_rsa; tgt=orangepi@192.168.2.29
opts=(-i "$key" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -S "$ctl")
trap 'ssh "${opts[@]}" -O exit "$tgt" 2>/dev/null || true; rm -rf "$dir"' EXIT
ssh "${opts[@]}" -M -f -N -o ExitOnForwardFailure=yes -L "$sock:127.0.0.1:5080" "$tgt" >/dev/null
email=$(vault kv get -mount=secret -field=email default/openobserve/root)
password=$(vault kv get -mount=secret -field=password default/openobserve/root)
now=$(( $(date +%s) * 1000000 ))
for day in 7 6 5 4 3 2 1; do
from=0
s=$(( now - day * 86400 * 1000000 )); e=$(( s + 86400 * 1000000 ))
sql='SELECT _timestamp, trace_id, span_id, service_name, start_time, end_time, flags, gen_ai_conversation_id, gen_ai_agent_name, gen_ai_operation_name, gen_ai_request_model, gen_ai_input_messages FROM "default" WHERE gen_ai_operation_name = '"'chat'"' AND gen_ai_input_messages LIKE '"'%tool_call_id%'"' ORDER BY _timestamp'
from=0
while :; do
  jq -n --arg sql "$sql" --argjson s $s --argjson e $e --argjson f $from '{query:{sql:$sql,start_time:$s,end_time:$e,from:$f,size:25}}' >"$dir/body.json"
  printf 'user = "%s:%s"\n' "$email" "$password" | curl -K - --unix-socket "$sock" -fsS --max-time 120 -H 'Content-Type: application/json' -X POST --data @"$dir/body.json" "http://localhost/api/default/_search?type=traces" >"$dir/page.json"
  n=$(jq '.hits | length' "$dir/page.json")
  jq -c '.hits[]' "$dir/page.json" >>"$out"
  [ "$(jq -r '.is_partial // false' "$dir/page.json")" = true ] && echo "PARTIAL day $day from $from"
  [ "$n" -lt 25 ] && break
  from=$(( from + 25 ))
done
echo "day -$day: $(( from + n )) rows"
done
echo "rows: $(wc -l <"$out"), bytes: $(wc -c <"$out")"
