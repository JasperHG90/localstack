#!/usr/bin/env bash
# Read-only SQL against prod OpenObserve default org traces; prints only aggregate rows.
# usage: o2q.sh <minutes> <sql>
set -euo pipefail
mins=$1; sql=$2
email=$(vault kv get -mount=secret -field=email default/openobserve/root)
password=$(vault kv get -mount=secret -field=password default/openobserve/root)
dir=$(mktemp -d); sock=$dir/o2.sock; ctl=$dir/c
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -S $ctl -M -f -N -o ExitOnForwardFailure=yes -L "$sock:127.0.0.1:5080" orangepi@192.168.2.29
trap 'ssh -S $ctl -O exit orangepi@192.168.2.29 2>/dev/null; rm -rf $dir' EXIT
now=$(( $(date +%s) * 1000000 )); start=$(( now - mins*60*1000000 ))
jq -n --arg sql "$sql" --argjson s $start --argjson e $now '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:200}}' > $dir/body.json
printf 'user = "%s:%s"\n' "$email" "$password" | curl -K - --unix-socket $sock -sS --max-time 60 -H 'Content-Type: application/json' -X POST --data @$dir/body.json "http://localhost/api/default/_search?type=traces" | jq -c '.hits // .'
