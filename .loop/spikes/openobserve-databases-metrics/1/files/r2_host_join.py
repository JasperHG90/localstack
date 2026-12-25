"""R2 spike for openobserve-databases-metrics.

Does renaming the database spans' peer address 192.168.2.30 -> firebat make
OpenObserve Enterprise v1.2.0's Databases > Metrics host panels (CPU, memory,
network) match hostmetrics host.name=firebat, and keep Top queries (/queries)
and Slowest calls (/samples) under one instance?

Local only: the production digest and env from
deployments/applications/services/openobserve.hcl, minus S3, AWS and OpenFGA,
and ZO_TELEMETRY off. Spans are shaped like psycopg 0.61b0 CLIENT spans
(db.system, db.name, db.statement, net.peer.name, net.peer.port). The host
panel queries and the host_name matcher are copied from the v1.2.0 web chunk
MetricsPage.BzCuzpnb.js (function Xt and the "host" section), with
$__rate_interval set to 5m. Invented names only.

Exit 0 only when the risk does not hold.
"""

import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

IMG = ("public.ecr.aws/zinclabs/openobserve-enterprise@sha256:"
       "fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc")
NAME = os.environ.get("O2_NAME", "spkdbm-r2-o2")
PORT = int(os.environ.get("O2_PORT", "5192"))
KEEP = os.environ.get("KEEP") == "1"
BASE = f"http://127.0.0.1:{PORT}"
USER, PW = "root@example.com", "Complexpass#123"
AUTH = "Basic " + base64.b64encode(f"{USER}:{PW}".encode()).decode()
IP, HOST = "192.168.2.30", "firebat"
STATEMENTS = [
    "SELECT id, plimvet FROM zarqon WHERE id = %s",
    "INSERT INTO zarqon (plimvet, durnak) VALUES (%s, %s)",
    "UPDATE zarqon SET durnak = %s WHERE id = %s",
    "SELECT count(*) FROM quelvat WHERE zarqon_id = %s",
]


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def attrs(d):
    out = []
    for k, v in d.items():
        val = {"intValue": str(v)} if isinstance(v, int) else {"stringValue": v}
        out.append({"key": k, "value": val})
    return out


def spans(peer, start_ns, n):
    out = []
    for i in range(n):
        stmt = STATEMENTS[i % len(STATEMENTS)]
        t0 = start_ns + i * 20 * 10**9
        dur = (2 + 7 * (i % 5)) * 10**6
        out.append({
            "traceId": secrets.token_hex(16), "spanId": secrets.token_hex(8),
            "name": stmt.split()[0] + " quornelt", "kind": 3,
            "startTimeUnixNano": str(t0), "endTimeUnixNano": str(t0 + dur),
            "attributes": attrs({"db.system": "postgresql", "db.name": "quornelt",
                                 "db.user": "spkuser", "db.statement": stmt,
                                 "net.peer.name": peer, "net.peer.port": 5432}),
            "status": {"code": 0},
        })
    return {"resourceSpans": [{
        "resource": {"attributes": attrs({"service.name": "openviking"})},
        "scopeSpans": [{"scope": {"name": "opentelemetry.instrumentation.psycopg",
                                  "version": "0.61b0"}, "spans": out}]}]}


def metric(name, points, unit, monotonic):
    return {"name": name, "unit": unit, "sum": {
        "aggregationTemporality": 2, "isMonotonic": monotonic,
        "dataPoints": [{"attributes": attrs(a), "startTimeUnixNano": str(points[0][0] - 60 * 10**9),
                        "timeUnixNano": str(t), "asDouble": float(v)} for t, a, v in points]}}


def hostmetrics(host, ts):
    cpu, mem, net, disk = [], [], [], []
    for i, t in enumerate(ts):
        for c in ("cpu0", "cpu1"):
            cpu.append((t, {"cpu": c, "state": "idle"}, 100 + i * 20.0))
            cpu.append((t, {"cpu": c, "state": "user"}, 10 + i * 10.0))
        for st, v in (("used", 2e9), ("free", 5e9), ("cached", 1e9)):
            mem.append((t, {"state": st}, v))
        for d in ("receive", "transmit"):
            net.append((t, {"device": "eth0", "direction": d}, 1e5 * (i + 1)))
        for d in ("read", "write"):
            disk.append((t, {"device": "sda", "direction": d}, 5e5 * (i + 1)))
    ms = [metric("system.cpu.time", cpu, "s", True), metric("system.memory.usage", mem, "By", False),
          metric("system.network.io", net, "By", True), metric("system.disk.io", disk, "By", True)]
    return {"resourceMetrics": [{
        "resource": {"attributes": attrs({"host.name": host, "os.type": "linux"})},
        "scopeMetrics": [{"scope": {"name": "github.com/open-telemetry/opentelemetry-collector-contrib/"
                                            "receiver/hostmetricsreceiver"}, "metrics": ms}]}]}


def norm_host(v):
    """normalizeInstanceHost from instanceMetrics.BeigiQkN.js."""
    h = (v or "").strip()
    c = h.rfind(":")
    if c >= 0 and c == h.find(":") and h[c + 1:].isdigit():
        h = h[:c]
    return h.rstrip(".").strip().lower() or None


def host_selector(instance):
    """Xt() from MetricsPage.BzCuzpnb.js: host_name=~"<escaped host>(\\..*)?"."""
    h = norm_host(instance)
    if not h or h in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return ""
    pattern = re.sub(r"[.*+?^${}()|[\]\\]", lambda m: "\\" + m.group(0), h) + r"(\..*)?"
    return 'host_name=~"' + pattern.replace("\\", "\\\\").replace('"', '\\"') + '"'


def host_panels(sel):
    idle = ",".join(x for x in ('state="idle"', sel) if x)
    return {
        "cpu": f"100 * (1 - sum(rate(system_cpu_time{{{idle}}}[5m])) / sum(rate(system_cpu_time{{{sel}}}[5m])))",
        "memory": f"sum by (host_name) (system_memory_usage{{{sel}}})",
        "network": f"sum by (host_name) (rate(system_network_io{{{sel}}}[5m]))",
        "disk": f"sum by (host_name) (rate(system_disk_io{{{sel}}}[5m]))",
    }


def promql(q, at):
    s, b = call("GET", "/api/default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": at}))
    return json.loads(b).get("data", {}).get("result", []) if s == 200 else ("ERR", s, b[:200])


def start():
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    env = {"ZO_LOCAL_MODE": "true", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
           "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_TELEMETRY": "false", "ZO_MMDB_DISABLE_DOWNLOAD": "true",
           "O2_SERVICE_STREAMS_ENABLED": "false", "RUST_LOG": "warn",
           "ZO_ROOT_USER_EMAIL": USER, "ZO_ROOT_USER_PASSWORD": PW}
    args = ["docker", "run", "-d", "--name", NAME, "--memory", "1536m", "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    subprocess.run(args + [IMG], check=True, capture_output=True)
    for _ in range(120):
        try:
            if urllib.request.urlopen(BASE + "/healthz", timeout=2).status == 200:
                return
        except Exception:
            time.sleep(1)
    raise SystemExit("openobserve did not start")


def rows(body):
    d = json.loads(body)
    return d.get("hits") or d.get("rows") or d.get("data") or []


def run():
    now = time.time_ns()
    ok = True
    # Before the rename: 10 spans to the IP, 25 to 15 min ago. After: 12 to firebat, the last ~5 min.
    for peer, start_ns, n in ((IP, now - 25 * 60 * 10**9, 10), (HOST, now - 5 * 60 * 10**9, 12)):
        s, b = call("POST", "/api/default/v1/traces", spans(peer, start_ns, n))
        print(f"ingest spans peer={peer} n={n}: {s} {b[:160]}")
    ts = [now - i * 30 * 10**9 for i in range(12, -1, -1)]
    for h in (HOST, "spkotherhost"):
        s, b = call("POST", "/api/default/v1/metrics", hostmetrics(h, ts))
        print(f"ingest hostmetrics host.name={h}: {s} {b[:160]}")
    time.sleep(10)

    s, b = call("GET", "/api/default/streams/default/schema?type=traces")
    if s == 200:
        print("trace o2_db_* fields:", sorted(f["name"] for f in json.loads(b).get("schema", []) if f["name"].startswith("o2_db")))

    rng = {"start_time": (now - 3600 * 10**9) // 1000, "end_time": (now + 120 * 10**9) // 1000}
    s, b = call("GET", "/api/default/db_monitoring/databases?" + urllib.parse.urlencode(rng))
    print("databases:", s, b[:1500])
    db = rows(b) if s == 200 else []
    instances = {r.get("db_instance"): r for r in db}
    print("instances:", {k: v.get("calls") for k, v in instances.items()})
    if HOST not in instances or instances[HOST].get("calls") != 12:
        print("FAIL: no instance named firebat holding all 12 post-rename calls")
        ok = False

    for inst in (HOST, IP):
        q = dict(rng, system="postgresql", instance=inst)
        s, b = call("GET", "/api/default/db_monitoring/queries?" + urllib.parse.urlencode(q))
        qr = rows(b) if s == 200 else []
        calls = sum(int(r.get("calls") or 0) for r in qr)
        print(f"queries instance={inst}: {s} rows={len(qr)} calls={calls} {b[:600]}")
        s2, b2 = call("GET", "/api/default/db_monitoring/samples?" + urllib.parse.urlencode(dict(q, limit=100)))
        sr = rows(b2) if s2 == 200 else []
        print(f"samples instance={inst}: {s2} rows={len(sr)} {b2[:400]}")
        if inst == HOST and (len(qr) != len(STATEMENTS) or calls != 12 or len(sr) == 0):
            print("FAIL: firebat Top queries / Slowest calls not whole")
            ok = False

    at = now // 10**9
    for inst, want in ((HOST, True), (IP, False)):
        sel = host_selector(inst)
        print(f"\nhost selector for instance {inst!r}: {sel}")
        for panel, q in host_panels(sel).items():
            res = promql(q, at)
            hosts = sorted({r.get("metric", {}).get("host_name", "") for r in res}) if isinstance(res, list) else res
            vals = [r.get("value") for r in res][:2] if isinstance(res, list) else []
            print(f"  {panel}: {len(res) if isinstance(res, list) else res} series hosts={hosts} {vals}")
            got = isinstance(res, list) and len(res) > 0
            if want and not got:
                print(f"  FAIL: {panel} empty for firebat")
                ok = False
            if want and panel != "cpu" and isinstance(res, list) and hosts != [HOST]:
                print(f"  FAIL: {panel} matched {hosts}")
                ok = False
            if not want and got:
                print(f"  note: {panel} also matched for the IP")

    print("\nRESULT", "risk does not hold" if ok else "risk holds")
    return 0 if ok else 1


def main():
    start()
    try:
        return run()
    finally:
        if not KEEP:
            subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
