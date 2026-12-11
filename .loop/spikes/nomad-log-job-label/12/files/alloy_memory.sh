#!/usr/bin/env bash
# Read-only: each node's reserved vs total memory in Nomad, and the running
# Alloy container's anonymous and file-backed RSS and cgroup limit events.
set -u
NM=/tmp/claude-1000/s/982613833943/scratchpad/nm
$NM node status -json | python3 -c 'import json,sys; [print(n["ID"], n["Name"]) for n in json.load(sys.stdin)]' | while read -r id name; do
  echo "$name: $($NM node status -verbose "$id" | sed -n "/Allocated Resources/{n;n;p}" | awk "{print \"reserved memory\", \$3, \$4}")"
done
$NM operator scheduler get-config | grep -i "memory oversubscription"
for t in localstack@192.168.2.46 orangepi@192.168.2.29 radxa@192.168.2.50 raspberry@192.168.2.47 firebat@192.168.2.30; do
  ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 "$t" '
    c=$(sudo -n podman ps -q --filter name=^alloy-); pid=$(sudo -n podman inspect -f "{{.State.Pid}}" "$c")
    cg=$(sudo -n podman inspect -f "{{.State.CgroupPath}}" "$c")
    echo "$(hostname) alloy: $(sudo -n grep -E "RssAnon|RssFile" /proc/$pid/status | tr -s " \t" " " | tr "\n" " ") oom_kill=$(sudo -n grep -h oom_kill /sys/fs/cgroup$cg/memory.events 2>/dev/null | head -1 | cut -d" " -f2)"'
done
