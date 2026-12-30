"""Live record of macbook-observability: counts from Prometheus and OpenObserve, no log text."""
import base64, json, os, re, secrets, subprocess, sys, time, urllib.parse, urllib.request
sys.path.insert(0, sys.argv[1] + "/cli")
from tests.fixtures.promql import metric_names
from pathlib import Path
ROOT = Path(sys.argv[1]); KEY = "/home/vscode/workspace/.ssh/id_rsa"; NODE = "hermes-macbook"
SSH = ["ssh", "-i", KEY, "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=6"]
def run(cmd, **k): return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60, **k).stdout
field = lambda f: run(["vault", "kv", "get", "-mount=secret" if False else f"-mount={os.environ.get('KVM','secret')}", f"-field={f}", "default/openobserve/root"]).strip()
AUTH = "Basic " + base64.b64encode(f"{field('email')}:{field('password')}".encode()).decode()
def oo(path, body=None):
    r = urllib.request.Request("https://openobserve.lab.orangecluster.nl/api/default/" + path, json.dumps(body).encode() if body else None, {"Authorization": AUTH, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
def oo_prom(q): return oo("prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q}))["data"]["result"]
def prom(queries):
    code = 'while read -r q; do curl -s -m 8 -G localhost:9090/api/v1/query --data-urlencode "query=$q"; echo; done'
    return [json.loads(x)["data"]["result"] for x in run([*SSH, "raspberry@192.168.2.47", code], input="\n".join(queries) + "\n").splitlines()]
now = int(time.time() * 1e6)
def sql(q, kind="logs", minutes=15):
    return oo(f"_search?type={kind}", {"query": {"sql": q, "start_time": now - minutes * 60_000_000, "end_time": int(time.time() * 1e6), "size": 100}})["hits"]
def panels(name):
    tabs = json.loads((ROOT / f"deployments/applications/openobserve/dashboards/{name}.json").read_text())["tabs"]
    return {m for t in tabs for p in t["panels"] for q in p["queries"] if p.get("queryType") == "promql" for m in metric_names(q["query"])}
node = sorted(m for n in ("node-detail", "cluster-overview") for m in panels(n) if m.startswith("node_"))
node = sorted(set(node)); client = sorted(m for m in panels("nomad") if m.lower().startswith("nomad_client_") and not re.search("allocs_(restart|oom_killed)$", m))
print("== metrics of the dashboards:", len(node), "node_*,", len(client), "nomad_client_*")
queries = [f'up{{job="{j}",node="{NODE}"}} == 1' for j in ("node", "nomad")] + [f'{{__name__=~"(?i){m}",instance="{NODE}"}}' for m in node + client]
missing = [q for q, r in zip(queries, prom([f"count({q})" for q in queries])) if not r]
print("missing in Prometheus:", missing)
print("missing in OpenObserve:", [m for m in ["up", *node, *client] if not oo_prom(f'count({m.lower()}{{instance="{NODE}"}})')])
print("== Hosts page")
for m in "cpu_time cpu_load_average_15m memory_usage memory_utilization filesystem_usage network_io".split():
    print("  system_" + m, len(oo_prom(f'count(system_{m}{{host_name="{NODE}"}})')) and "series: " + oo_prom(f'count(system_{m}{{host_name="{NODE}"}})')[0]["value"][1])
print("== logs of the last 15 minutes")
for r in sql(f"select nomad_job, task, stream, count(*) as lines from \"nomad\" where host='{NODE}' group by nomad_job, task, stream"): print("  nomad", r)
for r in sql(f"select unit, count(*) as lines from \"journal\" where host='{NODE}' group by unit"): print("  journal", r)
print("== a span over loopback")
tid = secrets.token_hex(16); t = time.time_ns()
span = {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "macbook-observability-check"}}]}, "scopeSpans": [{"spans": [{"traceId": tid, "spanId": secrets.token_hex(8), "name": "check", "kind": 1, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1000000)}]}]}]}
print("  sent:", run([*SSH, "localstack@192.168.2.32", "curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d @- http://127.0.0.1:4320/v1/traces"], input=json.dumps(span)))
for _ in range(12):
    time.sleep(3)
    found = sql(f"select count(*) as n from \"default\" where trace_id='{tid}'", "traces")
    if found and found[0]["n"]: break
print("  found:", found)
print("== alerts")
alerts = {a["name"]: a for a in json.loads((ROOT / "deployments/applications/openobserve/alerts/cluster-health.json").read_text())}
for n in ("NodeDown", "NodeCPUHigh", "NodeMemoryHigh", "NodeDiskLow", "HermesDown"):
    print("  ", n, "series now:", [r["metric"].get("instance") for r in oo_prom(alerts[n]["query_condition"]["promql"])])
live = oo("../v2/default/alerts?page_size=200".replace("../v2/default/", "../v2/default/")) if False else None
r = urllib.request.Request("https://openobserve.lab.orangecluster.nl/api/v2/default/alerts", headers={"Authorization": AUTH})
print("  HermesDown in OpenObserve:", [{k: a.get(k) for k in ("name", "enabled", "last_satisfied_at")} for a in json.load(urllib.request.urlopen(r, timeout=30))["list"] if a["name"] == "HermesDown"])
import yaml
cfg = (ROOT / "deployments/infrastructure/services/prometheus/prometheus.yml").read_text()
rule = [c for c in yaml.safe_load(re.sub(r"\{\{.*?\}\}", "0", cfg))["remote_write"][0]["write_relabel_configs"]]
keep = next(c for c in rule if c["action"] == "keep")["regex"]; drop = next(c for c in rule if c["action"] == "drop")["regex"]
rows = prom(['count by (__name__,job,le)({__name__!=""})'])[0]
sent = [r for r in rows if re.fullmatch(keep, f"{r['metric']['__name__']};{r['metric'].get('job','')}") and not re.fullmatch(drop, f"{r['metric']['__name__']};{r['metric'].get('le','')}")]
print("== live series sent to OpenObserve:", sum(int(r["value"][1]) for r in sent), "of", sum(int(r["value"][1]) for r in rows))
