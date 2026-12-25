#!/usr/bin/env bash
# Spike: how late do Bifrost chat spans with tool calls reach OpenObserve on
# prod? Lag = _o2_ingest_ts - _timestamp (span start). Prints counts only.
set -euo pipefail
days=${1:-30}
dir=$(mktemp -d); sock=$dir/o2.sock; ctl=$dir/ctl
key=/home/vscode/workspace/.ssh/id_rsa; tgt=orangepi@192.168.2.29
opts=(-i "$key" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -S "$ctl")
trap 'ssh "${opts[@]}" -O exit "$tgt" 2>/dev/null || true; rm -rf "$dir"' EXIT
ssh "${opts[@]}" -M -f -N -o ExitOnForwardFailure=yes -L "$sock:127.0.0.1:5080" "$tgt" >/dev/null
email=$(vault kv get -mount=secret -field=email default/openobserve/root)
password=$(vault kv get -mount=secret -field=password default/openobserve/root)
q() {
  local now start
  now=$(( $(date +%s) * 1000000 )); start=$(( now - days * 86400 * 1000000 ))
  jq -n --arg sql "$1" --argjson s "$start" --argjson e "$now" '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:100}}' >"$dir/body.json"
  printf 'user = "%s:%s"\n' "$email" "$password" |
    curl -K - --unix-socket "$sock" -fsS --max-time 300 -H 'Content-Type: application/json' \
      -X POST --data @"$dir/body.json" "http://localhost/api/default/_search?type=traces" | jq -c '.hits'
}
w="FROM \"default\" WHERE gen_ai_operation_name = 'chat' AND gen_ai_output_messages LIKE '%tool_calls%'"
echo "window: last $days days"
echo "chat spans with tool calls, lag in seconds (ingest minus span start):"
q "SELECT count(*) AS spans, min(_timestamp) AS oldest_us, max((_o2_ingest_ts - _timestamp) / 1000000) AS max_lag_s, approx_percentile_cont((_o2_ingest_ts - _timestamp) / 1000000, 0.99) AS p99_lag_s, approx_percentile_cont((_o2_ingest_ts - _timestamp) / 1000000, 0.999) AS p999_lag_s, max(duration / 1000000) AS max_duration_s $w"
echo "spans by lag bucket (s):"
q "SELECT CASE WHEN _o2_ingest_ts - _timestamp <= 240000000 THEN 'a<=240' WHEN _o2_ingest_ts - _timestamp <= 300000000 THEN 'b<=300' WHEN _o2_ingest_ts - _timestamp <= 600000000 THEN 'c<=600' WHEN _o2_ingest_ts - _timestamp <= 900000000 THEN 'd<=900' WHEN _o2_ingest_ts - _timestamp <= 1800000000 THEN 'e<=1800' ELSE 'f>1800' END AS bucket, count(*) AS spans $w GROUP BY bucket ORDER BY bucket"
echo "spans with no ingest timestamp:"
q "SELECT count(*) AS spans $w AND _o2_ingest_ts IS NULL"
