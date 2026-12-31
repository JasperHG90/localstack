#!/bin/bash
# Live record of Hermes 1.1.2 on the MacBook: counts and states only.
set -a; . /home/vscode/workspace/.devcontainer/.env; set +a; eval "$(localstack env)"
nomad job allocs -json hermes | python3 -c "
import json,sys
for a in json.load(sys.stdin):
  if a['DesiredStatus']=='run': print('alloc',a['TaskGroup'],a['ClientStatus'],{k:(v['State'],v['Restarts']) for k,v in a['TaskStates'].items()})"
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
echo "health $(curl -s -m 5 http://127.0.0.1:8642/health)"
ps axo command | grep -E "bin/hermes (gateway|dashboard)" | grep -v grep | grep -oE "/opt/nomad/hermes/[0-9.]+/.*(gateway run|dashboard)" | sort -u
echo "commit $(git -C /opt/nomad/hermes/1.1.2/src rev-parse HEAD)"
echo "copy: schema $(sqlite3 "file:/opt/nomad/hermes/data-0.23.4/state.db?immutable=1" 'select max(version) from schema_version'), sessions $(sqlite3 "file:/opt/nomad/hermes/data-0.23.4/state.db?immutable=1" 'select count(*) from sessions')"
echo "live: schema $(sqlite3 -readonly /opt/data/state.db 'select max(version) from schema_version'), sessions $(sqlite3 -readonly /opt/data/state.db 'select count(*) from sessions')"
ls -d /opt/nomad/hermes/0.23.4/src
/opt/nomad/hermes/1.1.2/src/.venv/bin/python - <<'P'
import json
from ruamel.yaml import YAML
c=YAML(typ="safe").load(open("/opt/data/config.yaml"))
print("config", c["delegation"], c["goals"], c["cron"], c["plugins"], c["dashboard"]["sessions"])
j=json.load(open("/opt/data/cron/jobs.json")); j=j.get("jobs",j); print("cron jobs that ran after the switch", [(str(x["last_run_at"])[:16], x["last_status"]) for x in j if str(x.get("last_run_at"))>"2026-12-30T23:37"]); print("cron jobs", len(j), "enabled", sum(1 for x in j if x.get("enabled",True)), "last run", max(str(x.get("last_run_at")) for x in j))
P
ls /opt/data/plugins | tr '\n' ' '; echo
curl -s -m 5 -o /dev/null -w "webhook without signature %{http_code}\n" -X POST -d '{}' http://127.0.0.1:8644/webhooks/cluster-maintainer
curl -s -m 5 -o /dev/null -w "a2a card %{http_code}\n" http://127.0.0.1:9900/.well-known/agent-card.json
L=$(ls -t /opt/data/logs/gateway.log /opt/data/logs/agent.log 2>/dev/null); grep -hE "Connected|connected|registered [0-9]+ tool|MCP.*tool|cron.*(start|tick)|ERROR" $L | tail -300 | grep -E "^2026-12-3[01] 23:(29|[345])|^2026-12-31" | sed -E 's/[0-9]{8,}/N/g; s/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+/MAIL/g' | cut -c1-190 | tail -25
M
curl -s -m 8 -o /dev/null -w "dashboard at the edge %{http_code}\n" https://hermes-gateway.lab.orangecluster.nl/
(cd /home/vscode/workspace && printf 'This is a connection check. Reply with the word "ready" only, and use no tools.\n' | timeout 60 python3 .claude/skills/ask-hermes/ask_hermes.py | grep -E '"(state|reply)"')
