#!/bin/bash
# Which grants let a service account read the nomad and journal logs and any metric, and nothing else? Prints status codes only.
set -u
cd /home/vscode/workspace; eval "$(localstack env </dev/null)"
O=https://openobserve.lab.orangecluster.nl/api/default; A=cm-spike@lab.orangecluster.nl; R=cm_spike
email=$(vault kv get -mount=secret -field=email default/openobserve/root); pass=$(vault kv get -mount=secret -field=password default/openobserve/root)
root(){ printf 'user = "%s:%s"\n' "$email" "$pass" | curl -K - -sS -m 20 -H 'Content-Type: application/json' "$@"; }
trap 'root -o /dev/null -w "delete account %{http_code}\n" -X DELETE $O/service_accounts/$A; root -o /dev/null -w "delete role %{http_code}\n" -X DELETE $O/roles/$R' EXIT
root -o /dev/null -w "account %{http_code}\n" -X POST -d "{\"email\":\"$A\",\"first_name\":\"spike\",\"last_name\":\"job\"}" $O/service_accounts
root -o /dev/null -w "role %{http_code}\n" -X POST -d "{\"role\":\"$R\"}" $O/roles
tok=$(root -X PUT -d '{}' "$O/service_accounts/$A?rotateToken=true" | jq -r .token)
me(){ printf 'user = "%s:%s"\n' "$A" "$tok" | curl -K - -s -m 20 -o /dev/null -w "%{http_code} " -H 'Content-Type: application/json' "$@"; }
now=$(date +%s)
search(){ me -d "{\"query\":{\"sql\":\"SELECT * FROM \\\"$2\\\" LIMIT 1\",\"start_time\":$(( (now-600)*1000000 )),\"end_time\":$((now*1000000)),\"from\":0,\"size\":1}}" "$O/_search?type=$1"; }
check(){ sleep 3; printf 'nomad '; search logs nomad; printf 'journal '; search logs journal; printf 'scores '; search logs _llm_scores; printf 'dbm '; search logs _o2_dbm_server; printf 'traces '; search traces default
 for q in up node_memory_MemAvailable_bytes 'sum(rate(node_cpu_seconds_total[5m]))'; do printf 'metric '; me -G --data-urlencode "query=$q" --data-urlencode "time=$now" $O/prometheus/api/v1/query; done; printf 'users '; me $O/users; printf 'ingest '; me -d '[]' $O/nomad/_json; echo; }
grant(){ root -o /dev/null -w "grant $1=$2 %{http_code}\n" -X PUT -d "{\"add\":[{\"object\":\"$1\",\"permission\":\"$2\"}],\"remove\":[],\"add_users\":[\"$A\"],\"remove_users\":[]}" $O/roles/$R; }
echo none; check
grant logs:nomad AllowGet; grant logs:journal AllowGet; check
grant metrics:_all_default AllowGet; check
