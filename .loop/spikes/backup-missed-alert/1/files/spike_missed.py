"""backup-missed-alert R1 spike. Local docker for OpenObserve, read-only on production.

(a) Local OpenObserve Enterprise v1.2.0: SQL alerts on a logs stream with an
    invented marker body, period 1560 min (26h). Which shape fires on zero
    matching rows and stays quiet when rows exist?
(b) Production, read-only: Nomad /v1/metrics (no token) exports
    nomad_nomad_job_summary_* for periodic children; Prometheus on ubuntu
    holds their history; the absence PromQL evaluated at past times.
    Then, locally, the same PromQL as an OpenObserve alert over
    JSON-ingested invented series.

Exit 0 when (a) or (b) gives a working alert.
"""

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, wait_http  # noqa: E402

P = "spkbma"
NET, O2N, SINKN = f"{P}-net", f"{P}-o2", f"{P}-sink"
PORT = 15611
BASE = f"http://127.0.0.1:{PORT}"
SSH = ["ssh", "-o", "BatchMode=yes", "-i", "/home/vscode/workspace/.ssh/id_rsa", "raspberry@192.168.2.47"]
ok = {}

SINK = '''
import http.server, json, time
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode(errors="replace")
        print("SINK " + json.dumps({"t": time.time(), "body": body}), flush=True)
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a): pass
http.server.HTTPServer(("", 8080), H).serve_forever()
'''
TEMPLATE = '{"alert":"{alert_name}","status":"{alert_status}","count":"{alert_count}","rows":"{rows}"}'

PRESENT = "bk-present: done, exit 0"
ABSENT = "bk-absent: done, exit 0"
PROM_EXPR = 'absent_over_time((nomad_nomad_job_summary_complete{{parent_id="{p}"}} > 0)[26h:5m])'


def chk(name, cond, detail=""):
    ok[name] = bool(cond)
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:500]}", flush=True)


# ---------- (b) production, read-only ----------

def prod_nomad():
    with urllib.request.urlopen("http://192.168.2.30:4646/v1/metrics?format=prometheus", timeout=15) as r:
        text = r.read().decode()
    rows = [ln for ln in text.splitlines()
            if ln.startswith("nomad_nomad_job_summary_") and 'parent_id="backup-' in ln]
    kinds = sorted({ln.split("{")[0] for ln in rows})
    children = sorted({ln.split('periodic_id="')[1].split('"')[0] + " " + ln.split('parent_id="')[1].split('"')[0]
                       for ln in rows})
    print("NOMAD child series:", len(rows), "metrics:", kinds, flush=True)
    print("NOMAD children:", children, flush=True)
    for ln in rows:
        if ln.startswith(("nomad_nomad_job_summary_complete", "nomad_nomad_job_summary_failed",
                          "nomad_nomad_job_summary_queued", "nomad_nomad_job_summary_running")):
            print("   ", ln.split('{')[0], ln.split('job="')[1].split('"')[0], ln.rsplit(" ", 1)[1])
    chk("b1 Nomad exports job_summary complete/failed/queued for periodic children (parent_id label)",
        all(any(ln.startswith(f"nomad_nomad_job_summary_{k}{{") for ln in rows)
            for k in ("complete", "failed", "queued")), len(rows))


def prom(q, t=None):
    args = ["curl", "-sG", "localhost:9090/api/v1/query", "--data-urlencode", f"'query={q}'"]
    if t:
        args += ["--data-urlencode", f"time={t}"]
    out = subprocess.run(SSH + [" ".join(args)], capture_output=True, text=True, timeout=60).stdout
    return json.loads(out)["data"]["result"]


def prod_prometheus():
    cfg = open("/home/vscode/workspace/deployments/infrastructure/services/prometheus/prometheus.yml").read()
    chk("b2 info: job_summary in remote-write keep list (expected absent today)",
        True, "nomad_nomad_job_summary" in cfg)
    sel = 'nomad_nomad_job_summary_complete{parent_id=~"backup-.*"}'
    first = {(r["metric"]["parent_id"], r["metric"]["periodic_id"]): float(r["value"][1])
             for r in prom(f"min_over_time(timestamp({sel})[30d:1m])")}
    last = {(r["metric"]["parent_id"], r["metric"]["periodic_id"]): float(r["value"][1])
            for r in prom(f"max_over_time(timestamp({sel})[30d:1m])")}
    mx = {(r["metric"]["parent_id"], r["metric"]["periodic_id"]): float(r["value"][1])
          for r in prom(f"max_over_time({sel}[30d])")}
    lives = []
    for k in sorted(first, key=lambda k: k[1]):
        h = (last[k] - first[k]) / 3600
        lives.append(h)
        print(f"PROM child {k[0]} start={time.strftime('%m-%d %H:%M', time.gmtime(int(k[1])))} "
              f"seen {h:.1f}h max_complete={mx.get(k)}", flush=True)
    done = [h for k, h in zip(sorted(first, key=lambda k: k[1]), lives) if mx.get(k) == 1.0]
    chk("b3 Prometheus holds child history (>=20 children over 30d), finished children kept ~4h until GC",
        len(first) >= 20 and done and max(done) < 6, f"{len(first)} children, finished lifetimes {min(done):.1f}-{max(done):.1f}h")
    want = {"2026-12-09T12:00:00Z": [], "2026-12-11T12:00:00Z": ["1"], "2026-12-13T12:00:00Z": ["1"]}
    good = True
    for t, exp in want.items():
        for p in ("backup-s3", "backup-postgres"):
            got = [r["value"][1] for r in prom(PROM_EXPR.format(p=p), t)]
            print(f"PROM absence @{t} {p}: {got} (want {exp})", flush=True)
            good = good and got == exp
    chk("b4 absence PromQL in Prometheus: quiet 12-09 (success in 26h), 1 on 12-11 and 12-13 (gap)", good)


# ---------- local OpenObserve ----------

def cleanup():
    sh("docker", "rm", "-f", "-v", SINKN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)


def setup():
    cleanup()
    sh("docker", "network", "create", NET)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "ZO_SSRF_ALLOWED_HOSTS": SINKN,
           # accept the invented metric samples from up to 40h ago
           "ZO_INGEST_ALLOWED_UPTO": "48"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080", "--tmpfs", "/data"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    sh("docker", "run", "-d", "--name", SINKN, "--network", NET, "python:3.12-alpine", "python", "-u", "-c", SINK)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    s, b = call(BASE, "POST", "/api/default/alerts/templates", ROOT,
                {"name": "spike_tpl", "body": TEMPLATE, "type": "http", "title": ""})
    print("template", s, b[:150])
    s, b = call(BASE, "POST", "/api/default/alerts/destinations", ROOT,
                {"name": "sink", "url": f"http://{SINKN}:8080/hook", "method": "post",
                 "skip_tls_verify": True, "template": "spike_tpl", "headers": {}, "type": "http"})
    print("destination", s, b[:150])


def ingest():
    now_us = int(time.time() * 1e6)
    logs = [{"_timestamp": now_us - i * 60_000_000, "body": b, "nomad_alloc_id": "0000"}
            for i, b in enumerate(["bk-present: starting", PRESENT, "unrelated line", "bk-absent: starting"])]
    s, b = call(BASE, "POST", "/api/default/nomad/_json", ROOT, logs)
    print("ingest logs", s, b[:200], flush=True)
    H = 3600 * 1_000_000
    samples = []

    def series(parent, start_h, end_h, value):
        t = now_us - int(start_h * H)
        while t <= now_us - int(end_h * H):
            samples.append({"__name__": "nomad_nomad_job_summary_complete", "__type__": "gauge",
                            "parent_id": parent, "exported_job": f"{parent}/periodic-{start_h}",
                            "value": value, "_timestamp": t})
            t += 60 * 1_000_000
    series("bk-ok", 10, 6, 1)          # finished 10h ago, GC'd 6h ago
    series("bk-stale", 32, 28, 1)      # last success 32h ago
    series("bk-stale", 20, 0, 0)       # then a child stuck pending until now
    series("bk-other", 3, 0, 0)        # keeps the stream alive; bk-never has no series at all
    s, b = call(BASE, "POST", "/api/default/ingest/metrics/_json", ROOT, samples)
    print("ingest metrics", len(samples), s, b[:300], flush=True)
    time.sleep(15)
    q = {"query": {"sql": 'SELECT count(*) AS n FROM "nomad" WHERE body LIKE \'%bk-present: done, exit 0%\'',
                   "start_time": now_us - 26 * H, "end_time": now_us + 60_000_000, "from": 0, "size": 10}}
    s, b = call(BASE, "POST", "/api/default/_search?type=logs", ROOT, q)
    print("search present count", s, b[:300], flush=True)
    for p in ("bk-ok", "bk-stale", "bk-never"):
        s, b = call(BASE, "GET", "/api/default/prometheus/api/v1/query?"
                    + urllib.parse.urlencode({"query": PROM_EXPR.format(p=p), "time": int(time.time())}), ROOT)
        print(f"O2 PROMQL {p}: {s} {b[:300]}", flush=True)


def sql_alert(name, sql, op, thr):
    return {
        "name": name, "stream_type": "logs", "stream_name": "nomad", "is_real_time": False,
        "enabled": True, "destinations": ["sink"], "context_attributes": {}, "row_template": "",
        "description": "spike", "pending_period_sec": 0,
        "query_condition": {"type": "sql", "sql": sql, "conditions": None, "aggregation": None,
                            "promql": None, "promql_condition": None},
        "trigger_condition": {"period": 1560, "operator": op, "threshold": thr, "frequency": 1,
                              "frequency_type": "minutes", "silence": 0, "timezone": "UTC"},
    }


def prom_alert(name, expr):
    return {
        "name": name, "stream_type": "metrics", "stream_name": "nomad_nomad_job_summary_complete",
        "is_real_time": False, "enabled": True, "destinations": ["sink"], "context_attributes": {},
        "row_template": "", "description": "spike", "pending_period_sec": 0,
        "query_condition": {"type": "promql", "promql": expr, "promql_multi_alert": False,
                            "promql_condition": {"column": "value", "operator": ">=", "value": 1}},
        "trigger_condition": {"period": 1, "operator": ">=", "threshold": 1, "frequency": 1,
                              "frequency_type": "minutes", "silence": 0, "timezone": "UTC"},
    }


def where(m):
    return f"FROM \"nomad\" WHERE body LIKE '%{m}%'"


def alerts():
    a = {}
    for tag, m in (("present", PRESENT), ("absent", ABSENT)):
        a[f"rows_lt1_{tag}"] = sql_alert(f"rows_lt1_{tag}", f"SELECT _timestamp, body {where(m)}", "<", 1)
        a[f"having_{tag}"] = sql_alert(f"having_{tag}",
                                       f"SELECT count(*) AS n {where(m)} HAVING count(*) < 1", ">=", 1)
        a[f"count_ge1_{tag}"] = sql_alert(f"count_ge1_{tag}", f"SELECT count(*) AS n {where(m)}", ">=", 1)
    for p in ("bk-ok", "bk-stale", "bk-never"):
        a[f"prom_{p}"] = prom_alert(f"prom_{p}", PROM_EXPR.format(p=p))
    for name, body in a.items():
        s, b = call(BASE, "POST", "/api/v2/default/alerts", ROOT, body)
        print(f"create {name}: {s} {b[:250]}", flush=True)
    return a


def hits():
    r = subprocess.run(["docker", "logs", SINKN], capture_output=True, text=True)
    out = {}
    for line in r.stdout.splitlines():
        if line.startswith("SINK "):
            h = json.loads(line[5:])
            try:
                n = json.loads(h["body"]).get("alert")
            except Exception:
                n = h["body"][:40]
            out[n] = out.get(n, 0) + 1
    return out


def main():
    try:
        prod_nomad()
        prod_prometheus()
    except Exception as e:  # production unreachable must not hide (a)
        chk("b production reads", False, repr(e))
    setup()
    ingest()
    created = alerts()
    t0 = time.time()
    print("waiting 240s for evaluations", flush=True)
    time.sleep(240)
    h = hits()
    print("SINK hits per alert:", h, flush=True)
    hs, hb = call(BASE, "GET", "/api/v2/default/alerts/history?" + urllib.parse.urlencode(
        {"start_time": int(t0 - 60) * 1_000_000, "end_time": int(time.time() + 60) * 1_000_000, "size": 200}), ROOT)
    try:
        for it in json.loads(hb).get("hits", []):
            print("HIST", it.get("alert_name"), it.get("status"), str(it.get("error") or "")[:200])
    except Exception:
        print("HISTORY raw", hs, hb[:1500])
    fires = lambda n: h.get(n, 0) > 0  # noqa: E731
    a_rows = fires("rows_lt1_absent") and not fires("rows_lt1_present")
    a_having = fires("having_absent") and not fires("having_present")
    chk("a1 SQL non-aggregate, trigger '<' 1: fires on zero rows, quiet when rows exist", a_rows)
    chk("a2 SQL count(*) HAVING count(*) < 1, trigger '>=' 1: fires on zero, quiet when rows exist", a_having)
    print("info count(*) without HAVING, '>=' 1: absent fired", fires("count_ge1_absent"),
          "present fired", fires("count_ge1_present"))
    b_o2 = fires("prom_bk-stale") and fires("prom_bk-never") and not fires("prom_bk-ok")
    chk("b5 O2 PromQL alert absent_over_time((x > 0)[26h:5m]): fires stale+never, quiet ok", b_o2)
    for n in ("rows_lt1_absent", "having_absent", "prom_bk-stale"):
        print(f"WORKING_JSON {n}:", json.dumps(created[n]))
    a_ok = a_rows or a_having
    b_ok = all(any(k.startswith(x) and v for k, v in ok.items()) for x in ("b1", "b3", "b4")) and b_o2
    print(f"RESULT (a) SQL logs alert works: {a_ok}; (b) Nomad metric PromQL works: {b_ok}")
    return 0 if (a_ok or b_ok) else 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        r = subprocess.run(["docker", "logs", O2N], capture_output=True, text=True)
        lines = [ln[:300] for ln in (r.stdout + r.stderr).splitlines() if "alert" in ln.lower()]
        print("--- o2 log tail (alert lines)\n" + "\n".join(lines[-40:]))
        cleanup()
    sys.exit(code)
