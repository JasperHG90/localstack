#!/bin/bash
# Runs the readers of server.py on the Mac's real databases over ssh, which has Full Disk Access.
# Prints counts only. Asks macOS for no permission.
set -eu
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
S=/tmp/claude-1000/s/239563633393/scratchpad/mactools
$M 'mkdir -p /tmp/mactools'
for f in main.swift server.py check.py; do $M "cat >/tmp/mactools/$f" <"$S/$f"; done
$M 'cd /tmp/mactools && swiftc -O main.swift -o MacTools && MAC_TOOLS_APP=/tmp/mactools/MacTools /opt/nomad/hermes/0.23.4/src/.venv/bin/python check.py'
