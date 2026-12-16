#!/bin/sh
# Runs inside the fake node: deploy.sh [extra nomad vars]
cd /root
nomad job stop -purge -detach sandbox >/dev/null 2>&1; sleep 3
nomad job run -detach -var "host_key=$(cat keys/host)
" -var "authorized_keys=$(cat keys/client.pub)" "$@" sandbox.nomad.hcl >/dev/null
for i in $(seq 40); do s=$(nomad job allocs -json sandbox | jq -r '.[0].ClientStatus'); [ "$s" = running ] && break; sleep 1; done
echo "sandbox alloc: $s"
