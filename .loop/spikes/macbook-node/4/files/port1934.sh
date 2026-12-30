#!/bin/bash
# Asks ten times, from a container in the VM, for the Mac's ports 1934 and 1935, with one fresh
# listener on each. Then asks for 1934 again with no listener.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes localstack@192.168.2.32 'bash -s' <<'EOF'
for p in 1934 1935; do nc -z -w1 127.0.0.1 $p 2>/dev/null && echo "left over listener on $p"; done
vm(){ /opt/nomad/lima-2.3.2/bin/limactl shell --workdir / sandbox "$@" </dev/null; }
P=()
for p in 1934 1935; do perl -MIO::Socket::INET -e 'alarm 100; $s=IO::Socket::INET->new(LocalAddr=>"127.0.0.1",LocalPort=>$ARGV[0],Listen=>5,ReuseAddr=>1) or die "bind $ARGV[0]\n"; while($c=$s->accept){print $c "hello\n"; close $c}' $p & P+=($!); done
sleep 1
vm docker run --rm python:3.13-slim bash -c 'for p in 1934 1935; do n=0; for i in 1 2 3 4 5 6 7 8 9 10; do timeout 2 bash -c "</dev/tcp/192.168.5.2/$p" 2>/dev/null && n=$((n+1)); done; echo "$p with a listener: open $n of 10"; done'
kill "${P[@]}"; sleep 1
vm docker run --rm python:3.13-slim bash -c 'timeout 2 bash -c "</dev/tcp/192.168.5.2/1934" 2>/dev/null && echo "1934 without a listener: open" || echo "1934 without a listener: not open"'
EOF
