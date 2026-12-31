#!/bin/bash
# Which output types crash /usr/bin/shortcuts when a shortcut gives back its input. Muted, because the shortcut speaks.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M' 2>&1 | grep -v "Bus error"
sw_vers -productVersion; m=$(osascript -e 'output muted of (get volume settings)'); osascript -e 'set volume output muted true'
i=$(perl -e 'alarm 10; exec @ARGV' shortcuts list -f Hermes --show-identifiers </dev/null | grep '^Say on the Mac (' | grep -oE '[0-9A-F]{8}-[0-9A-F-]{27}'); t=$(mktemp -d); printf 'één 🎉\ntwo' >$t/i.txt
for y in public.utf8-plain-text public.plain-text public.utf8-plain-text public.plain-text public.plain-text; do rm -f $t/o; perl -e 'alarm 12; exec @ARGV' shortcuts run $i --input-path $t/i.txt --output-path $t/o --output-type $y </dev/null >$t/e 2>&1; r=$?; cmp -s $t/i.txt $t/o && s=same || s=missing; echo "$y: exit $r, printed $(wc -c <$t/e | tr -d ' ') bytes, output $s"; done
osascript -e "set volume output muted $m"; rm -rf $t
M
