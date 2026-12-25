"""openobserve-alerts: can one destination + one template give each alert its own message?

Local docker only, invented data. Stack as spike openobserve-alerts/6:
OpenObserve Enterprise v1.2.0, Prometheus v3.2.1 remote_write, an invented
exporter, an HTTP sink. All writable data on tmpfs.

One destination "sink" with one template that prints {alert_description},
{description}, a context attribute {msg} and {rows}. Alerts with different
label sets (provider+instance, job+instance, none) each put labels inside their
description, their msg context attribute and their row_template. Also:
an alert-level "template" field naming a second template, and an alert on
stream "up" whose PromQL reads a metric that appears only later.

Exit 0 iff for alerts A (provider) and B (job) and C (no labels) one field of
the shared template carries that alert's own labels with no literal {x} left.
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, wait_http  # noqa: E402

P = "spkm"
NET, O2N, EXPN, SINKN, PROMN = f"{P}-net", f"{P}-o2", f"{P}-exp", f"{P}-sink", f"{P}-prom"
PORT = 15611
BASE = f"http://127.0.0.1:{PORT}"
CONF = "/tmp/claude-1000/spike-alerts-msg/conf"
LATE_AFTER = 230  # seconds after exporter start before lab_late_metric appears

EXPORTER = '''
import http.server, threading, time
T0 = time.time()
BASE = b"""# TYPE lab_provider_healthy gauge
lab_provider_healthy{provider="alpha"} 0
lab_provider_healthy{provider="gamma"} 1
"""
LATE = b"""# TYPE lab_late_metric gauge
lab_late_metric{key_name="kx7"} 1
"""
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
        self.wfile.write(BASE + (LATE if time.time() - T0 > %d else b""))
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(("", 8000), H)
s.serve_forever()
''' % LATE_AFTER

SINK = '''
import http.server, json, time
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode(errors="replace")
        print("SINK " + json.dumps({"t": time.time(), "path": self.path, "body": body}), flush=True)
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
http.server.HTTPServer(("", 8080), H).serve_forever()
'''

TEMPLATE = ('{"tpl":"shared","alert":"{alert_name}","d1":"{alert_description}","d2":"{description}",'
            '"msg":"{msg}","rows":"{rows}"}')
TEMPLATE2 = '{"tpl":"override","alert":"{alert_name}","msg":"{msg}"}'
ok = []


def chk(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:900]}", flush=True)


def cleanup():
    sh("docker", "rm", "-f", "-v", PROMN, EXPN, SINKN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)


def sink_hits():
    r = subprocess.run(["docker", "logs", SINKN], capture_output=True, text=True)
    return [json.loads(ln[5:]) for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("SINK ")]


def hits_for(name):
    out = []
    for h in sink_hits():
        try:
            j = json.loads(h["body"])
        except Exception:
            j = {"raw": h["body"]}
        if j.get("alert") == name or (f'"{name}"' in h["body"]):
            out.append((h["t"], j))
    return out


def alert_body(name, expr, desc, msg, row, op=">=", value=1, extra=None):
    b = {
        "name": name, "stream_type": "metrics", "stream_name": "up", "is_real_time": False,
        "enabled": True, "destinations": ["sink"], "context_attributes": {"msg": msg},
        "row_template": row, "description": desc,
        "query_condition": {"type": "promql", "promql": expr, "promql_multi_alert": True,
                            "promql_condition": {"column": "value", "operator": op, "value": value},
                            "sql": None, "conditions": None, "aggregation": None},
        "trigger_condition": {"period": 1, "operator": ">=", "threshold": 1, "frequency": 1,
                              "frequency_type": "minutes", "silence": 0, "cron": "", "timezone": "UTC"},
    }
    b.update(extra or {})
    return b


def setup():
    cleanup()
    os.makedirs(CONF, exist_ok=True)
    sh("docker", "network", "create", NET)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "ZO_MAX_FILE_RETENTION_TIME": "60", "ZO_SSRF_ALLOWED_HOSTS": SINKN}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080", "--tmpfs", "/data"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    sh("docker", "run", "-d", "--name", EXPN, "--network", NET, "python:3.12-alpine", "python", "-c", EXPORTER)
    sh("docker", "run", "-d", "--name", SINKN, "--network", NET, "python:3.12-alpine", "python", "-u", "-c", SINK)
    t_exp = time.time()
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "prometheus"})
    s, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next((t["token"] for t in json.loads(b).get("data", []) if t.get("name") == "prometheus"), "")
    chk("ingestion token minted", token.startswith("o2oi_"), token[:5])
    with open(f"{CONF}/o2token", "w") as f:
        f.write(token)
    with open(f"{CONF}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 15s
scrape_configs:
  - job_name: lab
    static_configs: [{{targets: ["{EXPN}:8000"]}}]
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
       "-v", f"{CONF}:/etc/prometheus:ro", "docker.io/prom/prometheus:v3.2.1",
       "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus")
    for name, body in (("shared_tpl", TEMPLATE), ("override_tpl", TEMPLATE2)):
        s, b = call(BASE, "POST", "/api/default/alerts/templates", ROOT,
                    {"name": name, "body": body, "type": "http", "title": ""})
        chk(f"template {name} created", s == 200, f"{s} {b[:200]}")
    s, b = call(BASE, "POST", "/api/default/alerts/destinations", ROOT,
                {"name": "sink", "url": f"http://{SINKN}:8080/hook", "method": "post",
                 "skip_tls_verify": True, "template": "shared_tpl", "headers": {}, "type": "http"})
    chk("one destination, shared template", s == 200, f"{s} {b[:200]}")
    print("waiting 90s for remote-written data", flush=True)
    time.sleep(90)
    return t_exp


def create(body):
    s, b = call(BASE, "POST", "/api/v2/default/alerts", ROOT, body)
    print(f"create {body['name']}: {s} {b[:300]}", flush=True)
    try:
        aid = json.loads(b).get("id")
    except Exception:
        aid = None
    if aid:
        gs, gb = call(BASE, "GET", f"/api/v2/default/alerts/{aid}", ROOT)
        print(f"READBACK {body['name']}: {gs} {gb[:1500]}", flush=True)
    return s, aid


def clean(v, want):
    """v carries every wanted label value and no {placeholder} left."""
    return isinstance(v, str) and all(w in v for w in want) and not re.search(r"\{[a-z_]+\}", v)


def main():
    t_exp = setup()
    s, b = call(BASE, "GET", "/api/default/prometheus/api/v1/query?" + urllib.parse.urlencode(
        {"query": "lab_late_metric", "time": int(time.time())}), ROOT)
    print("lab_late_metric before:", s, b[:300], flush=True)
    late_absent_at_create = s == 200 and '"result":[]' in b.replace(" ", "")
    t0 = time.time()
    alerts = {
        "m_provider": (alert_body("m_provider", "1 - lab_provider_healthy",
                                  "DESC provider {provider} at {instance} unhealthy",
                                  "MSG provider {provider} at {instance} unhealthy",
                                  "ROW provider={provider} instance={instance}"),
                       ["alpha", f"{EXPN}:8000"]),
        "m_job": (alert_body("m_job", "up == 0", "DESC job {job} target {instance} down",
                             "MSG job {job} target {instance} down", "ROW job={job} instance={instance}",
                             op="<=", value=0),
                  ["dead", f"{EXPN}:8999"]),
        "m_nolabel": (alert_body("m_nolabel", "count(up)", "DESC {value} targets",
                                 "MSG {value} targets", "ROW value={value}"), ["2"]),
        "m_override": (alert_body("m_override", "1 - lab_provider_healthy", "DESC override",
                                  "MSG provider {provider} via override", "ROW {provider}",
                                  extra={"template": "override_tpl"}), ["alpha"]),
        "m_late": (alert_body("m_late", "lab_late_metric > 0", "DESC key {key_name} late",
                              "MSG key {key_name} late", "ROW key={key_name}"), ["kx7"]),
    }
    created = {n: create(b) for n, (b, _) in alerts.items()}
    late_appear = t_exp + LATE_AFTER
    print(f"lab_late_metric appears at +{late_appear - t0:.0f}s after alert create", flush=True)
    for _ in range(36):
        time.sleep(10)
        if all(hits_for(n) for n in alerts) and time.time() - t0 > 150:
            break
    for h in sink_hits():
        print(f"SINKHIT +{h['t'] - t0:.0f}s {h['body'][:900]}", flush=True)

    fields = ("d1", "d2", "msg", "rows")
    works = {}
    for n in ("m_provider", "m_job", "m_nolabel"):
        hs = hits_for(n)
        want = alerts[n][1]
        works[n] = {f for f in fields if hs and all(clean(j.get(f), want) for _, j in hs)}
        print(f"{n}: {len(hs)} hits; fields with own labels and no leftovers: {sorted(works[n])}", flush=True)
    common_fields = set.intersection(*works.values())
    chk("one shared template field renders each alert's own labels, no literal {label}",
        bool(common_fields), {"common": sorted(common_fields), **{k: sorted(v) for k, v in works.items()}})

    ov = hits_for("m_override")
    print("override hits:", [j.get("tpl") for _, j in ov], flush=True)
    print("INFO alert-level template field honoured:", bool(ov) and all(j.get("tpl") == "override" for _, j in ov))

    late = hits_for("m_late")
    first_late = min((t for t, _ in late), default=None)
    print(f"INFO m_late created with status {created['m_late'][0]}; metric absent at create: "
          f"{late_absent_at_create}; first hit at "
          f"{None if first_late is None else round(first_late - t0)}s, metric appeared +{late_appear - t0:.0f}s",
          flush=True)
    print("INFO late alert works:", created["m_late"][0] == 200 and late_absent_at_create
          and first_late is not None and first_late >= late_appear, flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        r = subprocess.run(["docker", "logs", O2N], capture_output=True, text=True)
        lines = [ln[:300] for ln in (r.stdout + r.stderr).splitlines() if "alert" in ln.lower()]
        print("--- o2 log tail (alert lines)\n" + "\n".join(lines[-30:]))
        cleanup()
    sys.exit(code)
