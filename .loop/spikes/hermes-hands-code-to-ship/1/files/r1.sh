cd /opt/nomad/hermes/1.1.2/src
echo "environment of the two processes (names and paths only):"
for k in dashboard gateway; do p=$(pgrep -f "bin/hermes $k" | head -1); echo "$k pid $p"; ps eww -p $p | tr ' ' '\n' | grep -E '^(HERMES_HOME|HERMES_DESKTOP|HERMES_SESSION_[A-Z]*)='; done
lsof -p $(pgrep -f "bin/hermes dashboard" | head -1) 2>/dev/null | grep -o '/[^ ]*github_triage.db' | sort -u
echo "sessions of the desktop app in the main profile:"
.venv/bin/python - <<'PY'
import sqlite3
c=sqlite3.connect('file:/opt/data/state.db?mode=ro',uri=True)
print(c.execute("select source,count(*),max(started_at) from sessions group by source order by 3 desc").fetchall())
PY
grep -c "platform=desktop" /opt/data/logs/agent.log
echo "code:"; sed -n 493,496p tui_gateway/session_workdir.py; sed -n 932,940p tui_gateway/server.py
echo "other callers that set a source:"; grep -rnE "set_session_vars\(" --include='*.py' gateway cron tui_gateway hermes_cli plugins agent | grep -v "def " | cut -c1-170
