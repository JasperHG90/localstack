#!/bin/bash
# Live record of hermes-down-alert: the metric and the alert in OpenObserve, and a web form through Hermes.
S=/tmp/claude-1000/s/239563633393/scratchpad
set -a; . /home/vscode/workspace/.devcontainer/.env; set +a; eval "$(localstack env)"
printf '%s' 'Fill in the form at https://httpbin.org/forms/post with customer name "Test Person", pizza size medium and comments "blue kettle 4711", submit it, and show me the JSON that the page returned.' | bash $S/ask.sh > $S/form.out 2>&1 &
python3 - <<'P'
import base64, json, subprocess, time, urllib.parse, urllib.request
f = lambda x: subprocess.run(["vault","kv","get","-mount=secret",f"-field={x}","default/openobserve/root"],capture_output=True,text=True,check=True).stdout.strip()
auth = {"Authorization": "Basic " + base64.b64encode(f"{f('email')}:{f('password')}".encode()).decode()}
get = lambda p: json.load(urllib.request.urlopen(urllib.request.Request("https://openobserve.lab.orangecluster.nl/api/" + p, headers=auth), timeout=30))
q = 'nomad_nomad_job_summary_running{exported_job=~"hermes|hermes-runtime"}'
for r in get("default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q}))["data"]["result"]:
    print(r["metric"]["exported_job"], r["metric"]["task_group"], "=", r["value"][1], "age", round(time.time() - r["value"][0]), "s")
print("series at 0:", len(get("default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q + " == 0"}))["data"]["result"]))
print("alert:", [{k: a.get(k) for k in ("name", "enabled", "last_triggered_at", "last_satisfied_at")} for a in get("v2/default/alerts")["list"] if a["name"] == "HermesDown"])
P
wait; echo "== the form, through the running gateway"; cat $S/form.out
