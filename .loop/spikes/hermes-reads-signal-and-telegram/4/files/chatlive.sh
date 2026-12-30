#!/bin/bash
# Live record: a second playbook run, the four chat tools in the installed app, and the guard at the gateway.
S=/tmp/claude-1000/s/239563633393/scratchpad; T=$S/both
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
PY=/opt/nomad/hermes/0.23.4/src/.venv/bin/python
echo "== the second run of the playbook"
(cd $T/bootstrap && ANSIBLE_CONFIG=$PWD/ansible.cfg ansible-playbook -i inventory/macbook.ini -i inventory/cluster.ini playbooks/configure_macbook.yml 2>&1 | grep -A4 RECAP | cut -c1-90) >$S/c1 &
echo "== packages in the Python that MacTools runs"
$M "$PY -c 'import importlib.metadata as m; print({n: m.version(n) for n in (\"sqlcipher3\", \"telethon\", \"pyaes\", \"rsa\", \"cryptography\")})'"
echo "== the installed app over MCP"
python3 - <<P >$S/chatlive.py
import re
t = open("$S/maclive.py").read()
print(re.sub(r"CALLS = \{.*\}\n", 'CALLS = {"permissions": {}, "signal_chats": {}, "signal_read": {"chat": "none"}, "telegram_chats": {}, "telegram_read": {"chat": 1}}\n', t, count=1))
P
$M 'cat >/tmp/chatlive.py' <$S/chatlive.py
$M "$PY -u /tmp/chatlive.py /Applications/MacTools.app 2>&1 | grep -E '^[0-9]+ tools|^  [a-z_]+: (ok|refused)'; rm /tmp/chatlive.py"
wait; cat $S/c1
echo "== the running gateway"
printf 'Call the tool mcp__mac__telegram_chats and reply with its exact result or error, nothing else.' | bash "$S/ask.sh"
$M 'grep -a "MCP server .mac" /opt/data/logs/agent.log | tail -1 | grep -o "registered [0-9]* tool"'
