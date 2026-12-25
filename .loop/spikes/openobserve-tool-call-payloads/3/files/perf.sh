#!/usr/bin/env bash
# Performance gate: run the pairing SQL over each one-minute window of the
# busiest hour of the last 7 days (by bytes of input messages in chat spans
# with tool results). Prints timings and row counts only.
set -euo pipefail
D=/tmp/claude-1000/s/982613833943/scratchpad/sqlspike
S=$D/o2q.sh; SQL=$1
now=$(( $(date +%s) * 1000000 )); s=$(( now - 7*86400*1000000 ))
busy=$($S search $s $now "SELECT histogram(_timestamp, '1 hour') AS hour, count(*) AS spans, sum(length(gen_ai_input_messages)) AS bytes FROM \"default\" WHERE gen_ai_operation_name = 'chat' AND gen_ai_input_messages LIKE '%tool_call_id%' GROUP BY hour ORDER BY bytes DESC LIMIT 3")
echo "busiest hours: $busy"
hour=$(echo "$busy" | jq -r '.[0].hour')
h0=$(( $(date -u -d "$hour" +%s) * 1000000 ))
echo "hour start (UTC): $hour"
max=0
for m in $(seq 0 59); do
  ws=$(( h0 + m*60000000 )); we=$(( ws + 60000000 ))
  r=$($S took $ws $we "$(cat $SQL)")
  echo "minute $m: $r"
done | tee $D/perf.out
echo "slowest window (ms): $(jq -s 'map(.took) | max' <(sed 's/^minute [0-9]*: //' $D/perf.out))"
echo "total rows: $(jq -s 'map(.rows) | add' <(sed 's/^minute [0-9]*: //' $D/perf.out))"
