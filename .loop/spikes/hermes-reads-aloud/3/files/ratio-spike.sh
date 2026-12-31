#!/bin/bash
# Speaks an invented text of ten of the same sentences to its end, muted, and compares the time with `say` on the same text.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR -o ServerAliveInterval=30 localstack@192.168.2.32 'bash -s' <<'E'
v=$(osascript -e 'output muted of (get volume settings)'); osascript -e 'set volume output muted true'; trap 'osascript -e "set volume output muted $v"' EXIT
i=$(shortcuts list -f Hermes --show-identifiers </dev/null | grep "^Say on the Mac (" | grep -oE '[0-9A-F]{8}-[0-9A-F-]{27}'); t=$(mktemp -d)
python3 -c "print(' '.join(f'This is sentence number {n} of a long text that is read in one go.' for n in range(81,91)))" >$t/i.txt
echo "characters: $(wc -c <$t/i.txt)"
say -o $t/a.aiff -f $t/i.txt; echo "say needs: $(afinfo $t/a.aiff | grep -oE 'estimated duration: [0-9]+') seconds"
b=$(date '+%Y-%m-%d %H:%M:%S'); s=$(date +%s)
perl -e 'alarm 520; exec @ARGV' shortcuts run $i --input-path $t/i.txt </dev/null >$t/e 2>&1; echo "exit $? after $(( $(date +%s)-s )) seconds"
sleep 3
log show --start "$b" --style compact --predicate '(process == "coreaudiod" AND (eventMessage CONTAINS "StartIO: starting" OR eventMessage CONTAINS "StopIO: stopping")) OR eventMessage CONTAINS "skipping cycle"' 2>/dev/null | awk '/StartIO/{print "speaker on ", $2} /StopIO/{print "speaker off", $2} /skipping/{m++} END{print "missed deadlines", m+0}'
rm -rf $t
E
