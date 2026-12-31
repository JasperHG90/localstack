#!/bin/bash
/tmp/claude-1000/s/239563633393/scratchpad/live11.sh &
printf '%s\n' 'Run `uname -r` in your terminal and show only its output.' 'Search OpenViking with your viking tools for "homelab" and say only whether it answered, with no names or paths.' 'Call the mac calendars tool by its real name and quote the exact answer or refusal.' 'How many tools do you have, and do any names start with mobile_ ? One line, no list.' | timeout 100 bash /tmp/claude-1000/s/239563633393/scratchpad/ask.sh 2>&1 | grep -v "^ \|Traceback"
wait
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
echo "extra plugins on disk: $(ls /opt/data/plugins | grep -cE 'google|qqbot|weixin|mobile')"
for p in $(pgrep -f "bin/hermes (gateway|dashboard)"); do echo "open files of an environment Hermes made itself: $(lsof -p $p 2>/dev/null | grep -c /opt/data/installs/.*/environments)"; done
grep -hE "(✓|Listening|registered [0-9]+ tool|Connected|polling confirmed|serving Agent Card|Plugin discovery)" /opt/data/logs/gateway.log /opt/data/logs/agent.log | sort -u | awk '$0 > "2026-12-30 23:36"' | sed -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+/MAIL/g; s/[0-9]{9,}/N/g' | cut -c1-170 | tail -20
awk '$0 > "2026-12-30 23:36:00"' /opt/data/logs/errors.log | grep -E "ERROR" | sed -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+/MAIL/g' | cut -c1-200 | tail -8
grep -h '"tunnel' /dev/null; pgrep -fl "ssh.*tunnel_key" | wc -l
M
