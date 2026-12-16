#!/bin/bash
# Reads facts from the live nodes over SSH and changes nothing on them.
cd "$(dirname "$0")"; KEY=$(git rev-parse --show-toplevel)/.ssh/id_rsa
for h in firebat@192.168.2.30 orangepi@192.168.2.29 localstack@192.168.2.46 raspberry@192.168.2.47 radxa@192.168.2.50; do
  timeout 60 ssh -i "$KEY" -o BatchMode=yes -o ConnectTimeout=6 "$h" '
    echo "== $(hostname) $(uname -rm)"; podman --version; free -m | sed -n 2p; ls /dev/kvm 2>&1
    (zcat /proc/config.gz 2>/dev/null || cat /boot/config-$(uname -r)) | grep ARM64_VA_BITS=
    sudo -n podman ps -q | xargs sudo -n podman inspect --format "{{.HostConfig.Memory}}" | awk "{s+=\$1}END{print \"container memory limits MiB\", int(s/1048576)}"
    sudo -n podman stats --no-stream --format "{{.Name}} {{.MemUsage}}" | grep -E "^(hermes|prometheus)-" | sed -E "s/-[0-9a-f-]{36}//"'
done | tee results-nodes.txt
