# Starts Hermes 1.1.2 on a clone of its data: no Telegram, no mail, no cron jobs, other ports.
set -e
T=/opt/nomad/hermes/try; V=/opt/nomad/hermes/1.1.2; PORT=18642
A=$(ps axo command | grep -oE '/opt/nomad/data/alloc/[0-9a-f-]+' | sort | uniq -c | sort -rn | awk '{print $2}' | while read a; do [ -f $a/hermes/secrets/runtime_key ] && echo $a && break; done)
if [ ! -d $T ]; then cp -Rc /opt/data $T; fi
chmod 700 $T
rm -rf $T/cron/jobs.json $T/gateway.pid $T/gateway.lock $T/*.pid $T/.local/state/hermes/gateway-locks $T/gateway_state.json $T/.gateway_state_* $T/state/gateway.* $T/spawn-ledger.json* $T/processes.json* $T/gateway.sock
grep -vE '^(TELEGRAM_|EMAIL_|HERMES_HOME|WEBHOOK|A2A_)' /opt/data/.env > $T/.env
$V/src/.venv/bin/python - "$T" "$A" <<'P'
import sys
from ruamel.yaml import YAML
y = YAML(typ='safe'); y.default_flow_style = False
t, a = sys.argv[1:]
p = f"{t}/config.yaml"
c = y.load(open("/opt/data/config.yaml"))
c["gateway"]["platforms"] = {"a2a": {"enabled": False}, "webhook": {"enabled": False}}
c.setdefault("cron", {})["proactive"] = False
c.setdefault("plugins", {}).update(auto_update_check_hours=0, auto_apply=False)
c.setdefault("display", {})["prompt_suggestions"] = False
c.get("mcp_servers", {}).pop("github", None)
c["dashboard"] = {"sessions": "legacy"}
c["approvals"]["tools"] = {"todo_list": "deny"}
y.dump(c, open(p, "w"))
P
[ -f $T/.trykey ] || { umask 077; openssl rand -hex 24 > $T/.trykey; }
cd $V/src
env -i HOME=$T HERMES_HOME=$T HERMES_WRITE_SAFE_ROOT=$T TZ=UTC PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 NOMAD_ALLOC_DIR=$A/alloc \
  HERMES_WEB_DIST=$V/web HERMES_TUI_DIR=$V/tui HERMES_YOLO_MODE=true OPENVIKING_ENDPOINT="$(grep ^OPENVIKING_ENDPOINT= $T/.env | cut -d= -f2-)" \
  PATH=$V/bin:$V/src/.venv/bin:$V/node/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin LANG=en_US.UTF-8 TERMINAL_MAX_FOREGROUND_TIMEOUT=900 \
  API_SERVER_ENABLED=true API_SERVER_HOST=127.0.0.1 API_SERVER_PORT=$PORT API_SERVER_KEY="$(cat $T/.trykey)" \
  sh -c 'python scripts/docker_config_migrate.py; exec hermes gateway run' > $T/try.log 2>&1 &
P=$!; echo $P > $T/try.pid
i=0; until curl -s -m 2 -o /dev/null http://127.0.0.1:$PORT/health; do i=$((i+1)); [ $i -gt 45 ] && break; kill -0 $P 2>/dev/null || break; sleep 1; done
echo "up after $i s: $(curl -s -m 3 http://127.0.0.1:$PORT/health | cut -c1-200)"
