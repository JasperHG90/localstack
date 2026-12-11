#!/usr/bin/env bash
# Read-only on the nodes, local for the poller. Answers three things:
#  1. Did the kernel OOM-kill Alloy on any node in the last 7 days, at 128 MB?
#  2. How much memory does Alloy's Go runtime hold now (its own /metrics)?
#  3. How much anonymous memory does the poller need, on python:3.13-alpine,
#     for a 300-alloc response (5x jetson's 60), task_states=false?
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
echo "== 1 and 2: per node"
for t in localstack@192.168.2.46 orangepi@192.168.2.29 radxa@192.168.2.50 raspberry@192.168.2.47 firebat@192.168.2.30; do
  ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 "$t" '
    kills=$(sudo -n journalctl -k --since "-7 days" --no-pager 2>/dev/null | grep -ciE "oom-kill.*alloy|Killed process [0-9]+ \(alloy\)")
    m=$(curl -s -m 5 http://127.0.0.1:12345/metrics)
    g() { echo "$m" | awk -v k="$1" "\$1==k {printf \"%.1f\", \$2/1048576}"; }
    echo "$(hostname): alloy oom kills in 7d=$kills heap_inuse=$(g go_memstats_heap_inuse_bytes)MiB go_sys=$(g go_memstats_sys_bytes)MiB next_gc=$(g go_memstats_next_gc_bytes)MiB"'
done
echo "== 3: poller anonymous memory, local"
python3 "$HERE/poller_memory.py"
