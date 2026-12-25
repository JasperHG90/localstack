#!/usr/bin/env bash
# Read-only: for each node, the podman version and, per running container,
# whether containers/json reports any network and whether it carries the
# Nomad job label. Alloy's discovery.docker makes one target per reported
# network, so a container with none gets no target. Prints counts only.
set -u
for t in localstack@192.168.2.46 orangepi@192.168.2.29 radxa@192.168.2.50 raspberry@192.168.2.47 firebat@192.168.2.30; do
  ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 "$t" \
    'echo "$(hostname) $(sudo -n podman --version)"; sudo -n curl -s --unix-socket /run/podman/podman.sock http://d/v1.41/containers/json' |
  python3 -c '
import json, sys
head = sys.stdin.readline().strip()
cs = json.load(sys.stdin)
nonet = [c for c in cs if not (c.get("NetworkSettings") or {}).get("Networks")]
labelled = [c for c in cs if "com.hashicorp.nomad.job_name" in c["Labels"]]
print(f"{head}: containers={len(cs)} with_no_network={len(nonet)} job_labelled={len(labelled)} job_labelled_with_no_network={len([c for c in labelled if c in nonet])}")'
done
