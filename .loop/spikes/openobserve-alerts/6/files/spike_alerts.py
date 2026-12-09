"""openobserve-alerts R2/R3 spike, local docker only, invented data.

Usage: spike_alerts.py r2|r3

Stack: OpenObserve Enterprise v1.2.0 (no OpenFGA), Prometheus v3.2.1 scraping
an invented exporter on two ports plus a dead target, remote_write with an
o2oi_ token, and an HTTP sink as the alert destination.

r2: PromQL alerts fire per series with instance/provider reaching the
    template; absent()/absent_over_time() via the query API and in alerts.
r3: pending_period_sec delays the first notification; subqueries
    [10m:1m] and [26h:5m] run via the query API and in alerts.
"""

import json
import os
import subprocess
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, wait_http  # noqa: E402

MODE = sys.argv[1]
P = f"spk{MODE}"
NET, O2N, EXPN, SINKN, PROMN = f"{P}-net", f"{P}-o2", f"{P}-exp", f"{P}-sink", f"{P}-prom"
PORT = 15601 if MODE == "r2" else 15602
BASE = f"http://127.0.0.1:{PORT}"
CONF = f"/tmp/claude-1000/spike-alerts-r23/conf-{MODE}"
ok = []

EXPORTER = '''
import http.server, sys, threading
BODY = b"""# TYPE lab_provider_healthy gauge
lab_provider_healthy{provider="alpha"} 0
lab_provider_healthy{provider="beta"} 0
lab_provider_healthy{provider="gamma"} 1
"""
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
        self.wfile.write(BODY)
    def log_message(self, *a): pass
for port in (8000, 8001):
    s = http.server.ThreadingHTTPServer(("", port), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
threading.Event().wait()
'''

SINK = '''
import http.server, json, sys, time
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode(errors="replace")
        print("SINK " + json.dumps({"t": time.time(), "path": self.path, "body": body}), flush=True)
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    do_PUT = do_POST
    def log_message(self, *a): pass
http.server.HTTPServer(("", 8080), H).serve_forever()
'''

TEMPLATE = ('{"alert":"{alert_name}","status":"{alert_status}","instance":"{instance}",'
            '"provider":"{provider}","value":"{value}","count":"{alert_count}","rows":"{rows}"}')


def chk(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:600]}", flush=True)


def cleanup():
    sh("docker", "rm", "-f", "-v", PROMN, EXPN, SINKN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)


def promql(q):
    s, b = call(BASE, "GET", "/api/default/prometheus/api/v1/query?"
                + urllib.parse.urlencode({"query": q, "time": int(time.time())}), ROOT)
    return s, b


def prom_ref(q, t):
    """The same instant query answered by the Prometheus that scraped the data."""
    url = "http://127.0.0.1:9090/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": t})
    return sh("docker", "exec", PROMN, "wget", "-qO-", url, check=False)


def vec(b):
    try:
        return sorted((tuple(sorted(r["metric"].items())), r["value"][1]) for r in json.loads(b)["data"]["result"])
    except Exception:
        return None


def sink_hits():
    r = subprocess.run(["docker", "logs", SINKN], capture_output=True, text=True)
    out = []
    for line in (r.stdout + r.stderr).splitlines():
        if line.startswith("SINK "):
            out.append(json.loads(line[5:]))
    return out


def alert_body(name, expr, multi=False, pending=0, value=1, op=">="):
    return {
        "name": name, "stream_type": "metrics", "stream_name": "up", "is_real_time": False,
        "enabled": True, "destinations": ["sink"], "context_attributes": {},
        "row_template": "{instance} {provider} {value}", "description": "spike",
        "pending_period_sec": pending,
        "query_condition": {"type": "promql", "promql": expr, "promql_multi_alert": multi,
                            "promql_condition": {"column": "value", "operator": op, "value": value},
                            "sql": None, "conditions": None, "aggregation": None},
        "trigger_condition": {"period": 1, "operator": ">=", "threshold": 1, "frequency": 1,  # minutes
                              "frequency_type": "minutes", "silence": 0, "cron": "",
                              "timezone": "UTC"},
    }


def setup():
    cleanup()
    os.makedirs(CONF, exist_ok=True)
    sh("docker", "network", "create", NET)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "ZO_MAX_FILE_RETENTION_TIME": "60",
           # the SSRF guard refuses private-IP destinations; allow only the sink
           "ZO_SSRF_ALLOWED_HOSTS": SINKN}
    # data on tmpfs: the shared docker disk was full when this was written
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080", "--tmpfs", "/data"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    sh("docker", "run", "-d", "--name", EXPN, "--network", NET, "python:3.12-alpine", "python", "-c", EXPORTER)
    sh("docker", "run", "-d", "--name", SINKN, "--network", NET, "python:3.12-alpine", "python", "-u", "-c", SINK)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    s, b = call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "prometheus"})
    s, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next((t["token"] for t in json.loads(b).get("data", []) if t.get("name") == "prometheus"), "")
    chk("ingestion token minted", token.startswith("o2oi_"), token[:5])
    with open(f"{CONF}/o2token", "w") as f:
        f.write(token)
    with open(f"{CONF}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 15s
scrape_configs:
  - job_name: prometheus
    static_configs: [{{targets: ["127.0.0.1:9090"]}}]
  - job_name: lab
    static_configs: [{{targets: ["{EXPN}:8000", "{EXPN}:8001"]}}]
  - job_name: dead
    static_configs: [{{targets: ["{EXPN}:8999"]}}]
remote_write:
  - url: http://{O2N}:5080/api/default/prometheus/api/v1/write
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/o2token
    metadata_config:
      send: false
""")
    os.chmod(CONF, 0o755)
    for fn in ("o2token", "prometheus.yml"):
        os.chmod(f"{CONF}/{fn}", 0o644)
    sh("docker", "run", "-d", "--name", PROMN, "--network", NET, "--tmpfs", "/prometheus:uid=65534,gid=65534",
       "-v", f"{CONF}:/etc/prometheus:ro",
       "docker.io/prom/prometheus:v3.2.1", "--config.file=/etc/prometheus/prometheus.yml",
       "--storage.tsdb.path=/prometheus")
    s, b = call(BASE, "POST", "/api/default/alerts/templates", ROOT,
                {"name": "spike_tpl", "body": TEMPLATE, "type": "http", "title": ""})
    chk("template created", s == 200, f"{s} {b[:200]}")
    s, b = call(BASE, "POST", "/api/default/alerts/destinations", ROOT,
                {"name": "sink", "url": f"http://{SINKN}:8080/hook", "method": "post",
                 "skip_tls_verify": True, "template": "spike_tpl", "headers": {}, "type": "http"})
    chk("http destination to private sink created", s == 200, f"{s} {b[:200]}")
    print("waiting 100s for remote-written data", flush=True)
    time.sleep(100)
    s, b = promql('up')
    print("up:", s, b[:800], flush=True)
    chk("up has dead target at 0", s == 200 and '"dead"' in b, b[:300])


def create(name, expr, **kw):
    body = alert_body(name, expr, **kw)
    s, b = call(BASE, "POST", "/api/v2/default/alerts", ROOT, body)
    print(f"create {name}: {s} {b[:300]}", flush=True)
    aid = None
    try:
        aid = json.loads(b).get("id")
    except Exception:
        pass
    return s, aid, body


def hits_for(name):
    out = []
    for h in sink_hits():
        try:
            j = json.loads(h["body"])
        except Exception:
            j = {"raw": h["body"]}
        if j.get("alert") == name or name in h["body"]:
            out.append((h["t"], j))
    return out


def r2():
    queries = {
        "absent(up{job=\"nosuch\"})  [series missing]": 'absent(up{job="nosuch"})',
        "absent(up{job=\"lab\"})  [series present]": 'absent(up{job="lab"})',
        "absent(nosuch_metric)  [stream missing]": 'absent(nosuch_metric)',
        "absent_over_time(up{job=\"prometheus\"}[5m])  [present]": 'absent_over_time(up{job="prometheus"}[5m])',
        "absent_over_time(up{job=\"nosuch\"}[5m])  [series missing]": 'absent_over_time(up{job="nosuch"}[5m])',
        "absent_over_time(nosuch_metric[5m])  [stream missing]": 'absent_over_time(nosuch_metric[5m])',
        "1 - lab_provider_healthy": '1 - lab_provider_healthy',
        "up == 0": 'up == 0',
    }
    qres = {}
    for label, q in queries.items():
        s, b = promql(q)
        qres[label] = (s, b)
        print(f"QUERY {label}: {s} {b[:500]}", flush=True)
    t0 = time.time()
    created = {}
    for name, expr, multi in (
        ("r2_per_series", "1 - lab_provider_healthy", True),
        ("r2_collapsed", "1 - lab_provider_healthy", False),
        ("r2_absent_series", 'absent(up{job="nosuch"})', False),
        ("r2_absent_stream", 'absent(nosuch_metric)', False),
        ("r2_absent_ot_series", 'absent_over_time(up{job="nosuch"}[5m])', False),
        ("r2_absent_ot_stream", 'absent_over_time(nosuch_metric[5m])', False),
        ("r2_absent_present_ctl", 'absent_over_time(up{job="prometheus"}[5m])', False),
        ("r2_up_zero", 'up == 0', True),
    ):
        s, aid, body = create(name, expr, multi=multi,
                              **({"op": "<=", "value": 0} if name == "r2_up_zero" else {}))
        created[name] = (s, aid, body)
    print("waiting up to 300s for notifications", flush=True)
    for _ in range(30):
        time.sleep(10)
        names = {n for n in created if hits_for(n)}
        if {"r2_per_series", "r2_absent_series", "r2_up_zero"} <= names and time.time() - t0 > 200:
            break
    for h in sink_hits():
        print(f"SINKHIT +{h['t'] - t0:.0f}s {h['path']} {h['body'][:700]}", flush=True)
    for name, (s, aid, _) in created.items():
        if aid:
            gs, gb = call(BASE, "GET", f"/api/v2/default/alerts/{aid}/groups", ROOT)
            print(f"GROUPS {name}: {gs} {gb[:600]}", flush=True)
    hs, hb = call(BASE, "GET", "/api/v2/default/alerts/history?" + urllib.parse.urlencode(
        {"start_time": int(t0 - 60) * 1_000_000, "end_time": int(time.time() + 60) * 1_000_000, "size": 200}), ROOT)
    print("HISTORY:", hs, hb[:3000], flush=True)

    ps = hits_for("r2_per_series")
    pairs = {(j.get("instance"), j.get("provider")) for _, j in ps}
    want = {(f"{EXPN}:{p}", v) for p in ("8000", "8001") for v in ("alpha", "beta")}
    chk("per-series PromQL alert: one notification per firing series, instance+provider in template",
        want <= pairs, f"{len(ps)} hits, pairs={sorted(pairs, key=str)}")
    chk("gamma (healthy) never notified", not any(p == "gamma" for _, p in pairs), pairs)
    a_s = hits_for("r2_absent_series") + hits_for("r2_absent_ot_series")
    a_m = hits_for("r2_absent_stream") + hits_for("r2_absent_ot_stream")
    print("absence alerts: series-missing hits", len(a_s), "stream-missing hits", len(a_m), flush=True)
    chk("an absence alert fires in some form", a_s or a_m,
        {n: len(hits_for(n)) for n in created if n.startswith("r2_absent")})
    chk("absence control (series present) does not fire", not hits_for("r2_absent_present_ctl"))
    chk("up == 0 per-series alert names the dead instance",
        any(j.get("instance") == f"{EXPN}:8999" for _, j in hits_for("r2_up_zero")),
        [j for _, j in hits_for("r2_up_zero")][:2])
    print("WORKING_ALERT_JSON:", json.dumps(created["r2_per_series"][2]), flush=True)
    print("WORKING_ABSENCE_JSON:", json.dumps(created["r2_absent_series"][2]), flush=True)


def r3():
    t0 = time.time()
    created = {}
    for name, expr, pending in (
        ("r3_nopending", "1 - lab_provider_healthy", 0),
        ("r3_pending180", "1 - lab_provider_healthy", 180),
        ("r3_sub10m", "min_over_time((1 - lab_provider_healthy)[10m:1m])", 0),
        ("r3_sub26h", "min_over_time((1 - lab_provider_healthy)[26h:5m])", 0),
    ):
        s, aid, body = create(name, expr, pending=pending)
        created[name] = (s, aid, body)
        if aid:
            gs, gb = call(BASE, "GET", f"/api/v2/default/alerts/{aid}", ROOT)
            print(f"READBACK {name}: pending_period_sec in body:",
                  '"pending_period_sec":' + str(pending) in gb.replace(" ", ""), gb[:400], flush=True)
    print("waiting up to 420s", flush=True)
    for _ in range(42):
        time.sleep(10)
        if all(hits_for(n) for n in created) and time.time() - t0 > 300:
            break
    for h in sink_hits():
        print(f"SINKHIT +{h['t'] - t0:.0f}s {h['path']} {h['body'][:400]}", flush=True)
    hs, hb = call(BASE, "GET", "/api/v2/default/alerts/history?" + urllib.parse.urlencode(
        {"start_time": int(t0 - 60) * 1_000_000, "end_time": int(time.time() + 60) * 1_000_000, "size": 200}), ROOT)
    print("HISTORY:", hs, hb[:3000], flush=True)

    queries = {
        "[10m:1m]": 'min_over_time((1 - lab_provider_healthy)[10m:1m])',
        "[26h:5m]": 'min_over_time((1 - lab_provider_healthy)[26h:5m])',
        "[26h:5m] of bool comparison": 'min_over_time((lab_provider_healthy < bool 1)[26h:5m])',
    }
    sub_api = True
    for label, q in queries.items():
        t = int(time.time()) - 30
        s, b = call(BASE, "GET", "/api/default/prometheus/api/v1/query?"
                    + urllib.parse.urlencode({"query": q, "time": t}), ROOT)
        ref = prom_ref(q, t)
        print(f"QUERY {label} @ {t}: o2 {s} {b[:700]}\n    prometheus {ref[:700]}", flush=True)
        good = s == 200 and bool(vec(b)) and vec(b) == vec(ref)
        sub_api = sub_api and good
        chk(f"subquery {label}: OpenObserve answer non-empty and equal to Prometheus's", good,
            f"o2={vec(b)} prom={vec(ref)}")

    first = {n: (min(t for t, _ in hits_for(n)) - t0 if hits_for(n) else None) for n in created}
    print("FIRST NOTIFICATION (s after create):", first, flush=True)
    nop, pend = first["r3_nopending"], first["r3_pending180"]
    pending_ok = nop is not None and pend is not None and pend >= 170 and pend - nop >= 100
    chk("pending_period_sec=180 delays first notification >=170s and >=100s after the no-pending twin",
        pending_ok, f"nopending={nop} pending180={pend}")
    sub_ok = first["r3_sub10m"] is not None and first["r3_sub26h"] is not None and sub_api
    chk("subquery alerts [10m:1m] and [26h:5m] fire and the query API matches Prometheus", sub_ok, first)
    print("WORKING_PENDING_JSON:", json.dumps(created["r3_pending180"][2]), flush=True)
    print("WORKING_SUBQUERY_JSON:", json.dumps(created["r3_sub26h"][2]), flush=True)
    # Exit rule for r3: one of the two works.
    return pending_ok or sub_ok


def main():
    setup()
    if MODE == "r2":
        r2()
        print(f"R2: {sum(ok)}/{len(ok)}")
        return 0 if all(ok) else 1
    either = r3()
    print(f"R3: {sum(ok)}/{len(ok)} checks; pending or subquery works: {either}")
    return 0 if either else 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        print("--- o2 log tail (alert lines)")
        r = subprocess.run(["docker", "logs", O2N], capture_output=True, text=True)
        lines = [ln[:300] for ln in (r.stdout + r.stderr).splitlines() if "alert" in ln.lower()]
        print("\n".join(lines[-40:]))
        cleanup()
    sys.exit(code)
