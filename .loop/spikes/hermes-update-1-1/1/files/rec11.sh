#!/bin/bash
# Prints what the test copy of Hermes 1.1.2 showed; no personal data.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
T=/opt/nomad/hermes/try; V=/opt/nomad/hermes
echo "R1 commit $(git -C $V/1.1.2/src rev-parse HEAD) on $(uname -m)"; ls $V/1.1.2 | grep built | tr '\n' ' '; ls $V/1.1.2/web/index.html $V/1.1.2/tui 2>/dev/null | wc -l
$V/1.1.2/src/.venv/bin/python -c "import av,sqlcipher3,telethon,mcp; print('imports ok', av.__version__)"
echo "R2 health $(curl -s -m 5 http://127.0.0.1:18642/health)"
sqlite3 -readonly $T/state.db "select 'R3 schema of the test copy', max(version) from schema_version"
sqlite3 -readonly /opt/data/state.db "select 'R3 schema of the live data', max(version) from schema_version"
M
printf '%s\n' 'Run `uname -r; which browse` in your terminal and show the output only.' 'Call the mac calendars tool by its real name and quote its exact answer or refusal.' 'Search OpenViking with your viking tools for "homelab" and say only whether it answered, with no names or paths.' | ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash /tmp/ask11.sh'
