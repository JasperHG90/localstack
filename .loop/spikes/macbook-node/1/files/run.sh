#!/bin/bash
# Runs the test job on the MacBook and prints yes/no per question, never what an app holds.
export NOMAD_ADDR=http://192.168.2.30:4646 NOMAD_TOKEN=$(localstack token nomad 2>/dev/null)
J=macbook-spike
nomad job run -detach /tmp/claude-1000/s/239563633393/scratchpad/draft/spike/macbook-spike.nomad.hcl | head -1
for i in $(seq 60); do A=$(nomad job allocs -json $J); [ "$(echo "$A" | python3 -c 'import json,sys;print(sum(a["ClientStatus"] in("complete","failed") for a in json.load(sys.stdin)))')" = 3 ] && break; sleep 1; done
echo "$A" | python3 -c 'import json,sys
for a in json.load(sys.stdin):
  for t,s in (a["TaskStates"] or {}).items(): print(a["ID"],t,"failed" if s["Failed"] else "ok")' | sort -k2 | while read id t r; do
  echo "== $t: $r"
  nomad alloc logs $id $t 2>&1 | sed -E 's/lists=0/lists=none/; s/=[0-9]+$/=some/; s/(lists|days)=[1-9][0-9]*/\1=some/g; s/^[1-9][0-9]*$/some/; s/before=[0-9] //; s/after=[0-9] //'
done
nomad job stop -purge -detach $J >/dev/null
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 'echo "== seconds from boot to the first job Nomad could take after the last reboot"; b=$(sysctl -n kern.boottime | sed "s/.*{ sec = \([0-9]*\).*/\1/"); s=$(date -j -f "%Y-%m-%dT%H:%M:%S" "$(grep "node registration complete" /opt/nomad/log/nl.orangecluster.nomad.log | tail -1 | grep -oE "20[0-9-]+T[0-9:]+")" +%s); echo $((s-b)); fdesetup status'
