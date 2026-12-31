#!/bin/bash
# Live check of the installed MacTools.app: its files against the worktree, then live-window.sh, then the button beside a closed Spotify.
S=/tmp/claude-1000/s/239563633393/scratchpad; W=/home/vscode/workspace.worktrees/mac-tools-window/applications/mac-tools
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
a=$(cd $W; cat main.swift window.swift server.py Info.plist build.sh | sha256sum | cut -c1-16); b=$($M 'cd /opt/nomad/hermes/mac-tools; cat main.swift window.swift server.py Info.plist build.sh | shasum -a 256 | cut -c1-16')
echo "sources: worktree $a, Mac $b"; [ "$a" = "$b" ] || exit 1
bash $S/live-window.sh || exit 1
$M 'echo "Spotify running: $(pgrep -x Spotify | wc -l | tr -d " ")"; open /Applications/MacTools.app; sleep 7; perl -e "alarm 45; exec @ARGV" osascript -l JavaScript - 2>&1; r=$?; pkill -f "^/Applications/MacTools.app/Contents/MacOS/MacTools$"; osascript -e "tell application \"Spotify\" to quit"; exit $r' < $S/press.js
