#!/bin/bash
# Can a systemd forwarder on the board reach a container on an internal network, and refuse every machine but one?
S=$(dirname "$(readlink -f "$0")"); H=orangepi@192.168.2.48
ME=$($S/bin/ssh $H 'echo ${SSH_CONNECTION%% *}'); echo "this machine shows up as $ME"
for allowed in $ME 192.168.2.50; do
$S/bin/ssh $H "sudo docker network create --internal --subnet 172.30.0.0/24 fw-spike >/dev/null
sudo docker run -d --name fw-spike --network fw-spike --ip 172.30.0.10 cm-spike-fakes:riscv64 serve >/dev/null
printf '[Socket]\nListenStream=18080\nIPAddressDeny=any\nIPAddressAllow=$allowed\n' | sudo tee /run/systemd/system/fw-spike.socket >/dev/null
printf '[Unit]\nRequires=fw-spike.socket\n[Service]\nExecStart=/usr/lib/systemd/systemd-socket-proxyd 172.30.0.10:8000\nDynamicUser=yes\n' | sudo tee /run/systemd/system/fw-spike.service >/dev/null
sudo systemctl daemon-reload; sudo systemctl start fw-spike.socket; systemctl is-active fw-spike.socket; sudo docker ps -a --filter name=fw-spike --format '{{.Status}}'"
echo "allowed $allowed: from here $(curl -s -m 4 -o /dev/null -w "HTTP %{http_code}" http://192.168.2.48:18080/hello), from the gateway's node $($S/bin/ssh radxa@192.168.2.50 'curl -s -m 4 -o /dev/null -w "HTTP %{http_code}" http://192.168.2.48:18080/hello')"
$S/bin/ssh $H 'sudo systemctl stop fw-spike.socket fw-spike.service; sudo rm -f /run/systemd/system/fw-spike.*; sudo systemctl daemon-reload; sudo docker rm -f fw-spike >/dev/null; sudo docker network rm fw-spike >/dev/null; sudo docker volume rm fw-spike >/dev/null 2>&1; true'
done
