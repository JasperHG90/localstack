#!/bin/sh
# R1: jetson-orin-nano reaches api.telegram.org over TLS and has room for a 32 MB / 50 MHz job.
set -u
K=/home/vscode/workspace/.ssh/id_rsa
O="-i $K -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
code=$(ssh $O localstack@192.168.2.46 "curl -sS -m 10 -o /dev/null -w '%{http_code}' https://api.telegram.org/")
echo "telegram from jetson: HTTP $code"
q() { ssh $O raspberry@192.168.2.47 "curl -s -G localhost:9090/api/v1/query --data-urlencode 'query=$1{node=\"jetson-orin-nano\"}'" | python3 -c 'import sys,json;print(int(float(json.load(sys.stdin)["data"]["result"][0]["value"][1])))'; }
mem=$(q nomad_client_unallocated_memory); cpu=$(q nomad_client_unallocated_cpu)
echo "jetson unallocated: ${mem} MB, ${cpu} MHz"
[ "$code" -ge 200 ] && [ "$code" -lt 500 ] && [ "$mem" -ge 64 ] && [ "$cpu" -ge 100 ]
