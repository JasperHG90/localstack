#!/bin/bash
# Three checks the review of results.txt asked for. Writes results-followup.txt.
# First: KEEP=1 SETUP_ONLY=1 ./run.sh
cd "$(dirname "$0")"
IP=$(docker inspect spike-node -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
sbx(){ timeout 90 ssh -i work/keys/client -o ServerAliveInterval=3 -o ServerAliveCountMax=2 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -p 2222 agent@$IP "$@"; }
node(){ docker exec spike-node sh -c "$1"; }
deploy(){ node "/root/deploy.sh $*" >/dev/null 2>&1; sleep 3; }
died(){ node 'nomad alloc status $(nomad job allocs -json sandbox | jq -r ".[0].ID")' 2>/dev/null | grep -oE 'Exit Code: [0-9]+' | head -1; }
flood(){ sbx "python3 -c 'import subprocess as s; p=[s.Popen([\"sleep\",\"5\"]) for _ in range($1)]; print(len(p), \"started\")' 2>&1 | tail -1"; }
{
P="10.89.50.1:4646 $IP:4646 192.168.2.30:8200 192.168.2.50:1933"
deploy
echo "# Firewall: same sandbox, table removed, then loaded"
node 'nft delete table inet sandbox_egress'; sbx bash -s -- $P < sandbox/reach.sh
node 'nft -f /root/sandbox.nft'; echo "--"; sbx bash -s -- $P < sandbox/reach.sh
echo "# Floods: 600 processes on crun at 512, then 5000 at 4096 on both"
for c in "default 512 600 10" "default 4096 5000 3" "gvisor 4096 5000 3"; do
  set -- $c; n=0
  for i in $(seq $4); do deploy -var socket=$1 -var pids=$2; out=$(flood $3); sleep 1; d=$(died); [ "$d" ] && n=$((n+1)); echo "$1 pids_limit=$2 processes=$3 run $i: ${out:-no answer} $d"; done
  echo "$1 pids_limit=$2 processes=$3: $n of $4 killed the sandbox"
done
echo "# Chromium inside the sandbox, 1 GB cap, page text then peak MiB"
docker build -q -t spike-sandbox -f sandbox/browser.Dockerfile sandbox >/dev/null
docker save spike-sandbox | docker exec -i spike-node podman load >/dev/null 2>&1
for s in default gvisor; do for u in https://example.com https://en.wikipedia.org/wiki/Linux https://github.com/google/gvisor; do
  deploy -var socket=$s; t=$EPOCHREALTIME
  out=$(sbx "chromium --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --virtual-time-budget=8000 --dump-dom $u 2>/dev/null | wc -c")
  echo "$s $u: ${out:-no answer} bytes of page, $(echo $EPOCHREALTIME $t | awk '{printf "%.1f", $1-$2}') s, $(node /root/mem.sh), $(died)"
done; done
} 2>&1 | tee results-followup.txt
