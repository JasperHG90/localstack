#!/bin/bash
# 1. Can a key limited to two loopback listeners on radxa carry calls to loopback ports on the Mac?
# 2. Does a container in the VM reach a Mac listener bound to 127.0.0.1, through 192.168.5.2:1934?
K="-i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=5"; M="ssh $K localstack@192.168.2.32"; R="ssh $K radxa@192.168.2.50"
trap '$M "pkill -f tunrig; pkill -f \"http.server 1(934|9900)\"; rm -f /tmp/tunrig /tmp/tunrig.pub"; $R "cat /tmp/ak.bak > ~/.ssh/authorized_keys; cmp /tmp/ak.bak ~/.ssh/authorized_keys && echo key file restored; rm /tmp/ak.bak"' EXIT
$M 'rm -f /tmp/tunrig /tmp/tunrig.pub; ssh-keygen -q -t ed25519 -N "" -C tunrig -f /tmp/tunrig; for p in 1934 19900; do nohup /usr/bin/python3 -m http.server $p --bind 127.0.0.1 -d /var/empty >/dev/null 2>&1 </dev/null & done'
P=$($M cat /tmp/tunrig.pub); $R "umask 077; cp ~/.ssh/authorized_keys /tmp/ak.bak; [ -z \"\$(tail -c1 ~/.ssh/authorized_keys)\" ] || echo >> ~/.ssh/authorized_keys; echo 'restrict,port-forwarding,permitlisten=\"127.0.0.1:19900\",permitopen=\"127.0.0.1:1\",command=\"/bin/false\" $P' >> ~/.ssh/authorized_keys"
T="ssh -i /tmp/tunrig -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ExitOnForwardFailure=yes"
$M "nohup $T -N -R 127.0.0.1:19900:127.0.0.1:19900 radxa@192.168.2.50 >/tmp/tun.log 2>&1 </dev/null &"; sleep 4
echo "radxa loopback -> Mac: $($R curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:19900/)"
echo "LAN -> radxa: $(curl -s -m 3 -o /dev/null -w '%{http_code}' http://192.168.2.50:19900/)  LAN -> Mac: $(curl -s -m 3 -o /dev/null -w '%{http_code}' http://192.168.2.32:19900/)"
$M "$T radxa@192.168.2.50 id" </dev/null && echo "a shell: allowed" || echo "a shell: refused"
echo "another listener: $($M "$T -N -R 127.0.0.1:19901:127.0.0.1:19900 radxa@192.168.2.50" </dev/null 2>&1 | head -1)"
echo "second listener on a taken port: $($M "$T -N -R 127.0.0.1:19900:127.0.0.1:19900 radxa@192.168.2.50" </dev/null 2>&1 | head -1)"
echo "container -> Mac loopback 1934: $($M '$(ls -d /opt/nomad/lima-*/bin/limactl) shell --workdir /tmp sandbox docker run --rm --entrypoint curl hermes-runtime:rig -s -m 6 -o /dev/null -w "%{http_code}" http://192.168.5.2:1934/' </dev/null)"
