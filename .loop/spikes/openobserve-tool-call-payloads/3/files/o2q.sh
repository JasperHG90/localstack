#!/usr/bin/env bash
# usage: o2q.sh <mode> ...   modes: state | search <start_us> <end_us> <sql>
# Opens a tunnel per call; prints only what the jq filters keep.
set -euo pipefail
dir=$(mktemp -d); sock=$dir/o2.sock; ctl=$dir/ctl
key=/home/vscode/workspace/.ssh/id_rsa; tgt=orangepi@192.168.2.29
opts=(-i "$key" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -S "$ctl")
trap 'ssh "${opts[@]}" -O exit "$tgt" 2>/dev/null || true; rm -rf "$dir"' EXIT
ssh "${opts[@]}" -M -f -N -o ExitOnForwardFailure=yes -L "$sock:127.0.0.1:5080" "$tgt" >/dev/null
email=$(vault kv get -mount=secret -field=email default/openobserve/root)
password=$(vault kv get -mount=secret -field=password default/openobserve/root)
c() { printf 'user = "%s:%s"\n' "$email" "$password" | curl -K - --unix-socket "$sock" -fsS --max-time 300 -H 'Content-Type: application/json' "$@"; }
case $1 in
state)
  c http://localhost/api/default/pipelines | jq -c '[.list[] | select(.name=="tool_calls") | {id: .pipeline_id, type: .source.source_type, enabled, version, delay: .source.delay, start_at: .source.start_at}]'
  c http://localhost/api/default/functions | jq -c '[.list[].name | select(test("^tool_call_"))]'
  ;;
search)
  jq -n --arg sql "$4" --argjson s "$2" --argjson e "$3" '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:1000}}' >"$dir/body.json"
  c -X POST --data @"$dir/body.json" "http://localhost/api/default/_search?type=traces" | jq -c '.hits'
  ;;
providers)
  c http://localhost/api/default/providers | jq -c '[(.list // .)[] | {name, endpoint: (.endpoint // .base_url // .url), models: .availableModels, clef: ((.availableModels // []) | index("ollama/clef:27b") != null)}]'
  ;;
dump)
  c http://localhost/api/default/pipelines | jq '[.list[] | select(.name=="tool_calls")]'
  ;;
meta)
  jq -n --arg sql "$4" --argjson s "$2" --argjson e "$3" '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:50}}' >"$dir/body.json"
  c -X POST --data @"$dir/body.json" "http://localhost/api/_meta/_search?type=logs" | jq -c ".hits // ."
  ;;
took)
  jq -n --arg sql "$4" --argjson s "$2" --argjson e "$3" '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:1000}}' >"$dir/body.json"
  c -X POST --data @"$dir/body.json" "http://localhost/api/default/_search?type=traces" | jq -c "{took, rows: (.hits | length)}"
  ;;
esac
