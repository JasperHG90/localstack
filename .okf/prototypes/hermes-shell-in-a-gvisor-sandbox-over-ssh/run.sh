#!/bin/bash
# Rebuilds the whole spike and writes results.txt. Needs Docker. Took about twenty minutes.
# KEEP=1 leaves the containers up, and SETUP_ONLY=1 with it stops before the
# checks, which is what flood.sh needs. LAN_PROBES are extra host:port pairs that
# must be open from an ordinary container and blocked from the sandbox.
set -u
cd "$(dirname "$0")"
IMG=nousresearch/hermes-agent:v0.23.4
LAN_PROBES=${LAN_PROBES:-192.168.2.30:8200 192.168.2.50:1933}
clean(){ docker rm -f spike-node >/dev/null 2>&1; docker volume rm spike-containers >/dev/null 2>&1; docker network rm spike-net >/dev/null 2>&1; }
[ "${KEEP:-}" ] || trap clean EXIT
clean
rm -rf work && mkdir -p work/keys
ssh-keygen -qt ed25519 -N '' -C host -f work/keys/host
ssh-keygen -qt ed25519 -N '' -C hermes -f work/keys/client
docker build -q -t spike-node node >/dev/null && docker build -q -t spike-sandbox sandbox >/dev/null || exit 1
docker network create spike-net >/dev/null
docker run -d --name spike-node --network spike-net --privileged --cgroupns private --tmpfs /run --tmpfs /tmp \
  -v spike-containers:/var/lib/containers spike-node >/dev/null
sleep 6
docker save spike-sandbox | docker exec -i spike-node podman load >/dev/null 2>&1
for f in node/sandbox.nft node/deploy.sh node/mem.sh sandbox.nomad.hcl work/keys; do docker cp -q $f spike-node:/root/; done
docker exec spike-node sh -c 'nft -f /root/sandbox.nft
  podman network create --disable-dns --interface-name sbx0 --subnet 10.89.50.0/24 sandbox >/dev/null
  systemctl start nomad; sleep 10'
IP=$(docker inspect spike-node -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')

[ "${SETUP_ONLY:-}" ] && exit

deploy(){ docker exec spike-node /root/deploy.sh "$@" 2>/dev/null | grep 'sandbox alloc'; sleep 3; }
sbx(){ ssh -i work/keys/client -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -p 2222 agent@$IP "$@"; }
# hermes BACKEND SCRIPT, with SYNC_BACK, PLACEMENT and KEEPALIVE from the caller
hermes(){ docker run --rm --shm-size 512m --network spike-net -e SYNC_BACK -e PLACEMENT -e KEEPALIVE \
  -v "$PWD/hermes:/spike:ro" -v "$PWD/work/keys:/keys:ro" --user 0 --entrypoint sh $IMG /spike/run.sh "$@" 2>&1 \
  | grep -vE '^$|refusing to register|^\[browser-harness|install out of sync'; }
events(){ docker exec spike-node sh -c 'nomad alloc status $(nomad job allocs -json sandbox | jq -r ".[0].ID") | sed -n "/Recent Events/,\$p"' 2>/dev/null | grep -E 'Started|Terminated|Restarting'; }
{
echo "# 1. The job"; deploy
docker exec spike-node sh -c 'podman --version; runsc --version | head -1; nomad version | head -1
  podman inspect $(podman ps -q) --format "{{.OCIRuntime}} mem={{.HostConfig.Memory}} pids={{.HostConfig.PidsLimit}} caps={{.EffectiveCaps}}"'
echo "# 2. Reach: ordinary container, then sandbox"
docker run --rm -i --network spike-net --entrypoint bash $IMG -s -- $IP:4646 $LAN_PROBES < sandbox/reach.sh
echo "--"; sbx bash -s -- 10.89.50.1:4646 $IP:4646 $LAN_PROBES 169.254.169.254:80 < sandbox/reach.sh
echo "# 3. Tools, local backend"; hermes local tools_check.py
echo "# 4. Tools, ssh backend, default sync-back"; hermes ssh tools_check.py
echo "# 5. Tools, ssh backend, sync_back_max_bytes 0"; deploy; SYNC_BACK=0 hermes ssh tools_check.py | grep -E 'after exit|sync_back'
echo "# 6. Browser, ssh backend, default placement"; deploy; SYNC_BACK=0 hermes ssh browser.py | cut -c1-420
echo "# 7. Browser, ssh backend, placement gateway"; SYNC_BACK=0 PLACEMENT=gateway hermes ssh browser.py | cut -c1-420
echo "# 8. What browser_exec's Python can reach"; SYNC_BACK=0 PLACEMENT=gateway hermes ssh browser_escape.py
echo "# 9. One agent turn"; SYNC_BACK=0 KEEPALIVE=1 hermes ssh turn.py
for s in default gvisor; do
  for r in 1 2 3; do deploy -var socket=$s; echo "# 10. Speed, $s run $r, idle MiB: $(docker exec spike-node /root/mem.sh)"
    sbx 'uname -r; bash -s' < sandbox/bench.sh; echo "after MiB: $(docker exec spike-node /root/mem.sh)"; done
done
echo "# 11. Limits, crun, keepalive on"; deploy -var socket=default -var pids=512; SYNC_BACK=0 KEEPALIVE=1 hermes ssh failures.py | grep -v tar:; events
echo "# 12. Limits, gVisor, keepalive on"; deploy -var pids=512; SYNC_BACK=0 KEEPALIVE=1 hermes ssh failures.py | grep -v tar:; events
echo "# 13. Limits, gVisor, keepalive off"; deploy -var pids=512; SYNC_BACK=0 hermes ssh failures.py | grep -v tar:; events
} 2>&1 | tee results.txt
