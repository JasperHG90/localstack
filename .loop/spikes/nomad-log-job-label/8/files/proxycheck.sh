#!/usr/bin/env bash
# proxycheck.sh SSH_TARGET: run the proxy with the job's flags on 127.0.0.1:23750
# and a throwaway Alloy discovery.docker against it, report, clean up.
# The write and inspect probes aim only at a throwaway busybox container this
# script creates, so a proxy that failed open could touch nothing else.
set -u
T=$1
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=10 "$T" 'bash -s' <<'REMOTE'
set -u
P=ghcr.io/wollomatic/socket-proxy@sha256:b9e5b7e320287ea329229c9cbe9c2f78492befe408c4510c6c76cd897696fa88
sudo -n podman rm -f njl-proxy njl-alloy njl-target >/dev/null 2>&1
echo "podman $(sudo -n podman --version)"
sudo -n podman run -d --name njl-target docker.io/library/busybox:1.36 sleep 300 >/dev/null
tid=$(sudo -n podman ps -q --filter name=njl-target)
[ -n "$tid" ] || { echo "no throwaway target"; exit 1; }
sudo -n podman run -d --name njl-proxy --user 0:0 --network host \
  -v /run/podman/podman.sock:/run/podman/podman.sock $P \
  -socketpath=/run/podman/podman.sock -listenip=127.0.0.1 -proxyport=23750 \
  '-allowGET=^/(v1\.[0-9]+/)?(_ping|version|containers/json|networks)$' >/dev/null || echo "proxy start failed"
sleep 4
for req in "GET /_ping" "GET /v1.41/version" "GET /v1.41/containers/json" "GET /v1.41/networks" "POST /v1.41/containers/$tid/stop" "GET /v1.41/containers/$tid/json" "GET /v1.41/containers/$tid/logs"; do
  set -- $req; echo "$1 ${2/$tid/TARGET} -> $(curl -s -o /dev/null -w '%{http_code}' -m 5 -X $1 http://127.0.0.1:23750$2)"
done
echo "throwaway target still running: $(sudo -n podman ps -q --filter name=njl-target | wc -l)"
echo "proxy listens: $(sudo -n ss -ltnH 'sport = :23750' | awk '{print $4}')"
printf 'discovery.docker "c" {\n  host = "tcp://127.0.0.1:23750"\n}\n' > /tmp/njl-alloy.alloy
sudo -n podman run -d --name njl-alloy --network host -v /tmp/njl-alloy.alloy:/etc/njl.alloy:ro \
  docker.io/grafana/alloy:v1.19.2 run --server.http.listen-addr=127.0.0.1:12399 --storage.path=/tmp/a /etc/njl.alloy >/dev/null
sleep 15
curl -s -m 5 http://127.0.0.1:12399/api/v0/web/components/discovery.docker.c | python3 -c '
import json,sys
d=json.load(sys.stdin)
print("discovery health:", d["health"]["state"])
t=[e for e in d["exports"] if e["name"]=="targets"][0]["value"]["value"]
labels=[{kv["key"]:kv["value"]["value"] for kv in x["value"]} for x in t]
k="__meta_docker_container_label_com_hashicorp_nomad_job_name"
jobs=sorted({l[k] for l in labels if k in l})
print("targets:", len(labels), "with job_name:", sum(k in l for l in labels), "jobs:", jobs)'
sudo -n podman rm -f njl-proxy njl-alloy njl-target >/dev/null; rm -f /tmp/njl-alloy.alloy
echo "leftovers: $(sudo -n podman ps -a --filter name=njl- -q | wc -l)"
REMOTE
