#!/bin/bash
# Runs on the MacBook: does the amd64 hermes-runtime image take ssh logins and commands under gVisor in the VM,
# with its keys from the environment and its data in a Docker volume?
B=$HOME/hermes-rig; cd $B; L=$(ls -d /opt/nomad/lima-*/bin/limactl); d(){ $L shell --workdir /tmp sandbox docker "$@" </dev/null; }
trap 'd rm -f rig-rt >/dev/null; d volume rm rig-data >/dev/null' EXIT
d volume create rig-data >/dev/null; d run --rm -v rig-data:/opt/data --entrypoint chown hermes-runtime:rig 10000:10000 /opt/data
start(){ d run -d --name rig-rt --cap-drop ALL --cap-add SETUID --cap-add SETGID --cap-add SYS_CHROOT --cap-add FOWNER --security-opt no-new-privileges -v rig-data:/opt/data -p 127.0.0.1:2299:2222 -e OV_PROXY=192.168.5.2:1934 -e HK="$(base64 < hk)" -e AK="$(base64 < ck.pub)" --entrypoint sh hermes-runtime:rig -c 'mkdir -p /etc/sandbox /alloc /local /secrets; (umask 077; echo $HK | base64 -d > /etc/sandbox/host_key); echo $AK | base64 -d > /etc/sandbox/authorized_keys; unset HK AK; exec /usr/local/bin/start.sh' >/dev/null; sleep 6; }
s(){ ssh -i ck -p 2299 -o LogLevel=ERROR -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes agent@127.0.0.1 "$1" </dev/null; }
start; echo "runtime $(d inspect rig-rt --format '{{.HostConfig.Runtime}}')"
s 'uname -m; id -un; echo "keys in my env: $(env | grep -cE "^(HK|AK)=")"; echo "keys in pid 1: $(tr "\0" "\n" < /proc/1/environ 2>/dev/null | grep -cE "^(HK|AK)=")"; echo kept > /opt/data/x; ls -A /opt/data | tr "\n" " "; echo; time browse https://example.com 2>&1 | head -3; for a in 192.168.2.30/8200 192.168.5.2/22; do timeout 3 bash -c "</dev/tcp/$a" 2>/dev/null && echo "open $a" || echo "blocked $a"; done' 2>&1
d rm -f rig-rt >/dev/null; start; echo "after a new container: $(s 'cat /opt/data/x')"
