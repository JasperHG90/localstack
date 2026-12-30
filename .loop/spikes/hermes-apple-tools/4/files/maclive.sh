#!/bin/bash
# The Mac's app tools live: updates by the playbook, the installed app over MCP, the gateway, the guard.
S=/tmp/claude-1000/s/239563633393/scratchpad; W=/home/vscode/workspace.worktrees/hermes-apple-tools
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
APP=/Applications/MacTools.app
play() { # play TREE: the role from the MacTools steps on, for the Mac only
  (cd "$1/bootstrap" && ANSIBLE_CONFIG=$PWD/ansible.cfg timeout 300 ansible-playbook -i inventory/macbook.ini -i inventory/cluster.ini \
    playbooks/configure_macbook.yml --limit hermes_macbook --start-at-task "Copy the sources of MacTools" 2>/dev/null) |
    awk '/^TASK/{t=$0} /^changed:/{print "   changed:", t} /ok=/{print "  ", $0}' | tr -d '*'
}
echo "== update by the playbook with a changed source, back again, and once more"
rm -rf "$S/other"; mkdir "$S/other"; cp -r "$W/bootstrap" "$W/applications" "$S/other/"
echo "// another build" >>"$S/other/applications/mac-tools/main.swift"
$M "codesign -d -r- $APP 2>/dev/null | sed 's/^designated => //' >/tmp/req; codesign -dvvv $APP 2>&1 | grep ^CDHash="
play "$S/other"
$M "codesign -dvvv $APP 2>&1 | grep ^CDHash=; codesign --verify -R=\"\$(cat /tmp/req)\" $APP && echo 'the update meets the requirement of the build before it'"
play "$W"; play "$W"
$M "codesign -dvvv $APP 2>&1 | grep ^CDHash=; codesign --verify -R=\"\$(cat /tmp/req)\" $APP && echo 'and so does the last build'; rm /tmp/req"
echo "== the installed app over MCP, with HOME=/opt/data"
$M 'cat >/tmp/maclive.py' <"$S/maclive.py"
$M "/opt/nomad/hermes/0.23.4/src/.venv/bin/python -u /tmp/maclive.py $APP 2>&1; rm /tmp/maclive.py; sleep 2; echo servers left without a client: \$(ps -axo ppid=,command= | grep -c '^ *1 .*[M]acTools')"
echo "== the running gateway"
$M 'grep -a "MCP" /opt/data/logs/agent.log | grep -a "mac" | tail -2 | cut -c1-200; ps -axo command= | grep -c "[M]acTools serve-inner\|[M]acTools.app/Contents/Resources/server.py"'
printf 'Call the tool mcp__mac__calendars and reply with its exact result or error, nothing else.' | bash "$S/ask.sh"
