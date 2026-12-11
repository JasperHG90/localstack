#!/usr/bin/env bash
# Read-only: the alloy task's memory per node, as the highest value Nomad's
# allocation metrics in Prometheus recorded over the last 7 days. Prometheus is
# cluster-only, so it is queried from ubuntu over ssh.
set -u
q() {
  ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 raspberry@192.168.2.47 \
    "curl -s -m 20 --get http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=$1'" |
  python3 -c '
import json, sys
d = json.load(sys.stdin)
for r in sorted(d["data"]["result"], key=lambda r: r["metric"].get("instance", "")):
    m = r["metric"]
    print("  ", m.get("host", m.get("instance", "?")), m.get("alloc_id", "")[:8], round(float(r["value"][1]) / 2**20, 1), "MiB")'
}
echo "max over 7d of nomad_client_allocs_memory_rss (task alloy):"
q 'max by (host) (max_over_time(nomad_client_allocs_memory_rss{task="alloy"}[7d]))'
echo "max over 7d of nomad_client_allocs_memory_usage (task alloy):"
q 'max by (host) (max_over_time(nomad_client_allocs_memory_usage{task="alloy"}[7d]))'
echo "max over 7d of nomad_client_allocs_memory_cache (task alloy):"
q 'max by (host) (max_over_time(nomad_client_allocs_memory_cache{task="alloy"}[7d]))'
echo "max over 7d of nomad_client_allocs_memory_max_usage (task alloy):"
q 'max by (host) (max_over_time(nomad_client_allocs_memory_max_usage{task="alloy"}[7d]))'
