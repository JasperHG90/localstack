#!/bin/bash
# Runs on the Mac. Makes a throwaway network, firewall table and containers in the VM, and removes them.
export PATH=/opt/nomad/lima-2.3.2/bin:$PATH
limactl shell --workdir / sandbox sudo bash -s <<'VM'
set -u
clean() {
  docker rm -f shipprobe-a shipprobe-b >/dev/null 2>&1
  docker network rm shipprobe >/dev/null 2>&1
  nft delete table inet shipprobe 2>/dev/null
}
clean; trap clean EXIT
before=$(docker ps --format '{{.ID}} {{.Names}}' | sort)
main=$(docker ps --format '{{.ID}} {{.Image}}' | awk '/hermes-runtime/{print $1; exit}')
image=$(docker inspect -f '{{.Config.Image}}' "$main")
ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$main")
nft -f - <<'NFT' || exit 1
table inet shipprobe {
  chain forward {
    type filter hook forward priority -10; policy accept;
    iifname "shipprobe0" ct state established,related accept
    iifname "shipprobe0" ip daddr 192.168.5.2 tcp dport 1936 accept
    iifname "shipprobe0" ip daddr { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10, 169.254.0.0/16 } drop
    iifname "shipprobe0" meta nfproto ipv6 drop
  }
  chain input {
    type filter hook input priority -10; policy accept;
    iifname "shipprobe0" ct state new drop
  }
}
NFT
docker network create --opt com.docker.network.bridge.name=shipprobe0 shipprobe >/dev/null || exit 1
cat > /tmp/shipprobe.sh <<'IN'
t() { timeout 4 bash -c "</dev/tcp/$1/$2" 2>/dev/null && echo "  $3: open" || echo "  $3: closed"; }
echo "  resolver: $(grep nameserver /etc/resolv.conf | tr '\n' ' ')"
getent hosts github.com >/dev/null && echo "  dns as given: works" || echo "  dns as given: FAILS"
echo "nameserver 1.1.1.1" > /etc/resolv.conf 2>/dev/null
getent hosts github.com >/dev/null && echo "  dns written by the start script: works" || echo "  dns written by the start script: FAILS"
t 192.168.5.2 1934 "OpenViking proxy"
t 192.168.5.2 1936 "git push proxy"
t 192.168.2.30 443 "lab edge"
t 192.168.5.2 8644 "Hermes webhook"
t MAINIP 2222 "main sandbox ssh"
t 1.1.1.1 443 "internet"
IN
sed -i "s/MAINIP/$ip/" /tmp/shipprobe.sh
run() { docker run --name "$1" -i --rm --network "$2" --entrypoint bash "$image" -s < /tmp/shipprobe.sh 2>&1; }
echo "own network:"; run shipprobe-a shipprobe
echo "default bridge, like the main sandbox:"; run shipprobe-b bridge
rm -f /tmp/shipprobe.sh
clean
[ "$before" = "$(docker ps --format '{{.ID}} {{.Names}}' | sort)" ] && echo "running containers: unchanged"
docker network ls --format '{{.Name}}' | grep -c shipprobe
free -m | sed -n 2p; nproc
VM
