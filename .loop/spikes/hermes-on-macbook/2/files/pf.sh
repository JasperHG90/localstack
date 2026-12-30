#!/bin/bash
# Do pf rules in an anchor of the stock pf.conf admit only a named address to a port, and leave ssh alone?
K="-i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o ConnectTimeout=5"; M="ssh $K localstack@192.168.2.32"; R="ssh $K radxa@192.168.2.50"
trap '$M "sudo pfctl -q -a com.apple/250.hermes -F rules 2>/dev/null; [ -s /tmp/pf.tok ] && sudo pfctl -q -X \$(cat /tmp/pf.tok) 2>/dev/null; pkill -f http.server.*1990[0-9]; rm -f /tmp/pf.tok"' EXIT
$M 'cd /tmp; for p in 19900 19901; do nohup /usr/bin/python3 -m http.server $p --bind 0.0.0.0 -d /var/empty >/dev/null 2>&1 </dev/null & done; sleep 2'
probe(){ for p in 19900 19901; do echo "$1 radxa:$p $($R curl -s -o /dev/null -m 4 -w '%{http_code}' http://192.168.2.32:$p/) here:$p $(curl -s -o /dev/null -m 4 -w '%{http_code}' http://192.168.2.32:$p/) mac:$p $($M curl -s -o /dev/null -m 4 -w '%{http_code}' http://127.0.0.1:$p/)"; done; }
probe before
$M 'printf "%s\n" "pass in quick proto tcp from 192.168.2.50 to any port 19900" "pass in quick on lo0 all" "block return in quick proto tcp to any port {19900 19901}" | sudo pfctl -q -a com.apple/250.hermes -f - ; sudo pfctl -E 2>&1 | sed -n "s/^Token : //p" > /tmp/pf.tok; sudo pfctl -s info 2>/dev/null | head -1'
probe after; $M echo "ssh still works"
