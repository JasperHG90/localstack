#!/bin/bash
# Builds a signed copy of MacTools with a window beside the real app, opens it, and prints the
# permissions both have and what the window shows. No personal data: states and tool names only.
S=/tmp/claude-1000/s/239563633393/scratchpad
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
tar -C $S/window-spike -cf - main.swift window.swift server.py Info.plist build.sh | $M 'D=$HOME/mac-tools-spike; pkill -f "mac-tools-spike/out/MacTools.app/Contents/MacOS/MacTools"; tar -C $D/src -xf -; R=/opt/nomad/hermes; P=$R/1.1.2/src/.venv/bin/python; sw_vers -productVersion; xcode-select -p
bash $D/src/build.sh $D/src $R/mac-tools-key $D/out $P
for a in /Applications $D/out; do $P -I $D/p.py $a/MacTools.app 2>&1 | tail -1 | sed "s#/Users/[^/]*#~#" | cut -c1-200; done
open -n $D/out/MacTools.app; sleep 12'
$M "perl -e 'alarm 50; exec @ARGV' osascript -l JavaScript - 2>&1" < $S/mtread.js
r=$?
$M 'pkill -f "mac-tools-spike/out/MacTools.app/Contents/MacOS/MacTools"' || true
exit $r
