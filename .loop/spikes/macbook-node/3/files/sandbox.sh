#!/bin/bash
# Starts a container through Nomad on the MacBook and asks what it runs on and reaches.
# Ports 1934 and 1935 have a real listener on the Mac while it runs.
D=/tmp/claude-1000/s/239563633393/scratchpad/draft/spike
export NOMAD_ADDR=http://192.168.2.30:4646 NOMAD_TOKEN=$(localstack token nomad 2>/dev/null)
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32"
$M 'for p in 1934 1935; do perl -MIO::Socket::INET -e "alarm 75; \$s=IO::Socket::INET->new(LocalAddr=>\"127.0.0.1\",LocalPort=>$p,Listen=>5,ReuseAddr=>1) or die; while(\$c=\$s->accept){print \$c \"hello\n\"; close \$c}" >/dev/null 2>&1 & done; sleep 1; for p in 1934 1935 4646; do nc -z -w2 127.0.0.1 $p && echo "Mac listens on $p"; done'
nomad job run -detach $D/sandbox.nomad.hcl | head -1
for i in $(seq 40); do S=$(nomad job allocs -json macbook-sandbox); [ "$(echo "$S" | python3 -c 'import json,sys;print(sum((a["TaskStates"] or {}).get("probe",{}).get("State")=="running" for a in json.load(sys.stdin)))')" = 1 ] && break; sleep 1; done
sleep 12; ID=$(echo "$S" | python3 -c 'import json,sys;print(json.load(sys.stdin)[0]["ID"])')
nomad alloc logs $ID probe
echo "== the VM"
$M 'bash -s' <<'EOF'
vm(){ /opt/nomad/lima-2.3.2/bin/limactl shell --workdir / sandbox "$@" </dev/null; }
echo "runtime of the job: $(vm docker inspect -f '{{.HostConfig.Runtime}} (empty: the default, {{.Driver}})' $(vm docker ps -q | head -1)); Docker's default: $(vm docker info -f '{{.DefaultRuntime}}')"
echo "mounts from the Mac: $(vm cat /proc/mounts | grep -cE 'virtiofs|9p|sshfs')"
echo "job folders in the VM: $(vm sudo find /opt/nomad -type d | wc -l | tr -d ' '), files in them: $(vm sudo find /opt/nomad -type f | wc -l | tr -d ' ')"
echo "files there on the Mac: $(find /opt/nomad/data/alloc -type f | wc -l | tr -d ' ')"
EOF
nomad job stop -purge -detach macbook-sandbox >/dev/null
