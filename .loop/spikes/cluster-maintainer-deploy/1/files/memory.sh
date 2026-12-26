#!/bin/bash
# Run all programs on the board against the fakes, ask six questions at once, and show each program's peak memory.
S=$(dirname "$(readlink -f "$0")"); H=orangepi@192.168.2.48
tar cz -C $S/cm compose.spike.yaml local/fakes | $S/bin/ssh $H 'mkdir -p ~/cm-spike && tar xz -C ~/cm-spike'
$S/bin/ssh $H 'cd ~/cm-spike; C="docker compose -p cm-spike --profile fakes -f compose.spike.yaml"
$C up -d --wait >/dev/null 2>&1; echo "up: $?"
for i in 1 2 3 4 5 6; do $C run --rm -T ask ask http://orchestrator:8080/ /secrets/orchestrator-token "why does web restart?" >out.$i 2>&1 & done; wait
grep -l "out of memory" out.* | wc -l | sed "s/$/ of 6 answered/"
for c in $($C ps -q); do echo "$(docker inspect -f "{{.Name}}" $c) peak $(( $(cat /sys/fs/cgroup/system.slice/docker-$c.scope/memory.peak) / 1048576 )) MiB"; done
free -m | sed -n 1,2p; $C down -v >/dev/null 2>&1; rm -rf ~/cm-spike'
