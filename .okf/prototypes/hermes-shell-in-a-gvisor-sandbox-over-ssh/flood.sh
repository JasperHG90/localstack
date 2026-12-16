#!/bin/bash
# Starts 600 processes ten times in a fresh gVisor sandbox, at two pids_limit
# values, and writes results-flood.txt. First: KEEP=1 SETUP_ONLY=1 ./run.sh
cd "$(dirname "$0")"
IP=$(docker inspect spike-node -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
sbx(){ timeout 40 ssh -i work/keys/client -o ServerAliveInterval=3 -o ServerAliveCountMax=2 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -p 2222 agent@$IP "$@"; }
node(){ docker exec spike-node sh -c "$1"; }
A='nomad job allocs -json sandbox | jq -r ".[0].ID"'
for pids in 512 4096; do
  crash=0
  for i in $(seq 10); do
    node "/root/deploy.sh -var pids=$pids" >/dev/null 2>&1; sleep 2
    out=$(sbx "python3 -c 'import subprocess as s; p=[s.Popen([\"sleep\",\"5\"]) for _ in range(600)]; print(len(p))' 2>&1 | tail -1")
    sleep 1
    end=$(node "nomad alloc status \$($A)" 2>/dev/null | grep -oE 'Exit Code: [0-9]+' | head -1)
    [ "$end" ] && { crash=$((crash+1)); why=$(node "nomad alloc logs -stderr \$($A)" 2>&1 | grep -iE 'runtime|thread|panic|fatal' | head -2); }
    echo "pids_limit=$pids run $i: ${out:-no answer} ${end:+sandbox died, $end. $why}"
  done
  echo "pids_limit=$pids: $crash of 10 killed the sandbox"
done | tee results-flood.txt
