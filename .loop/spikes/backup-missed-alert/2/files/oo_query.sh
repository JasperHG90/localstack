#!/usr/bin/env bash
# Run one SQL query against OpenObserve's logs search over an SSH tunnel.
set -euo pipefail
mount=$1; sql=$2; minutes=${3:-60}
email=$(vault kv get -mount="$mount" -field=email default/openobserve/root)
password=$(vault kv get -mount="$mount" -field=password default/openobserve/root)
dir=$(mktemp -d); sock=$dir/oo.sock; ctl=$dir/ctl
ssh_opts=(-i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -S "$ctl")
trap 'ssh "${ssh_opts[@]}" -O exit orangepi@192.168.2.29 2>/dev/null || true; rm -rf "$dir"' EXIT
ssh "${ssh_opts[@]}" -M -f -N -o ExitOnForwardFailure=yes -L "$sock:127.0.0.1:5080" orangepi@192.168.2.29 >/dev/null
end=$(( $(date +%s) * 1000000 )); start=$(( end - minutes * 60 * 1000000 ))
jq -n --arg sql "$sql" --argjson s "$start" --argjson e "$end" '{query:{sql:$sql,start_time:$s,end_time:$e,from:0,size:200}}' > "$dir/body.json"
printf 'user = "%s:%s"\n' "$email" "$password" |
  curl -K - --unix-socket "$sock" -fsS --max-time 180 -H 'Content-Type: application/json' \
    --data @"$dir/body.json" 'http://localhost/api/default/_search?type=logs'
