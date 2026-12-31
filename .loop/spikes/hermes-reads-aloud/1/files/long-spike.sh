#!/bin/bash
# Speaks an invented text of about 6000 characters, muted, for 30 seconds, then interrupts the program.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'E'
v=$(osascript -e 'output muted of (get volume settings)'); osascript -e 'set volume output muted true'
i=$(shortcuts list -f Hermes --show-identifiers </dev/null | grep "^Say on the Mac (" | grep -oE '[0-9A-F]{8}-[0-9A-F-]{27}'); t=$(mktemp -d); b=$(date '+%Y-%m-%d %H:%M:%S')
python3 -c "print(' '.join(f'This is sentence number {n} of a long text that is read in one go.' for n in range(1,91)))" >$t/i.txt
echo "characters: $(wc -c <$t/i.txt)"; echo "began ${b#* }"
shortcuts run $i --input-path $t/i.txt </dev/null >$t/e 2>&1 & p=$!
sleep 30; kill -INT $p; echo "interrupted $(date +%H:%M:%S)"; sleep 4; osascript -e "set volume output muted $v"
log show --start "$b" --style compact --predicate '(process == "coreaudiod" AND (eventMessage CONTAINS "StartIO: starting" OR eventMessage CONTAINS "StopIO: stopping")) OR eventMessage CONTAINS "skipping cycle"' 2>/dev/null | awk '/StartIO/{print "speaker on ", $2} /StopIO/{print "speaker off", $2} /skipping/{m++} END{print "missed deadlines", m+0}'; rm -rf $t
E
