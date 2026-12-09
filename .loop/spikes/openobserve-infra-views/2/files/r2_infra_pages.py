"""R2 spike: can OpenObserve Enterprise v1.2.0's Infra > Hosts and Databases pages
be filled from OTel hostmetrics + postgresql receiver metrics alone?

Runs a local O2 with ZO_DB_MONITORING_ENABLED=true, sends invented OTLP/HTTP JSON
metrics shaped like the hostmetrics and postgresql receivers, then calls the
same APIs the pages call (queries copied from the v1.2.0 web chunks
hostsQueries._PqcJetU.js, useDbmScope.uXJ8pb2w.js, instanceMetrics.BeigiQkN.js).
Exit 0 only if the Hosts list and the Databases list both show data.
"""

import base64
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import urllib.error

IMG = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
NAME, PORT = "o2-r2-spike", 5093
BASE = f"http://127.0.0.1:{PORT}"
AUTH = "Basic " + base64.b64encode(b"root@example.com:Complexpass#123").decode()


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def attrs(d):
    out = []
    for k, v in d.items():
        out.append({"key": k, "value": {"intValue": str(v)} if isinstance(v, int) else {"stringValue": v}})
    return out


def gauge(name, points, unit="1", is_sum=False, monotonic=False):
    dps = [{"attributes": attrs(a), "timeUnixNano": str(ts), **({"asDouble": float(v)} if isinstance(v, float) else {"asInt": str(v)})}
           for ts, a, v in points]
    m = {"name": name, "unit": unit}
    if is_sum:
        m["sum"] = {"dataPoints": [dict(p, startTimeUnixNano=str(points[0][0] - 60 * 10**9)) for p in dps],
                    "aggregationTemporality": 2, "isMonotonic": monotonic}
    else:
        m["gauge"] = {"dataPoints": dps}
    return m


def payload(resource, scope, metrics):
    return {"resourceMetrics": [{"resource": {"attributes": attrs(resource)},
                                 "scopeMetrics": [{"scope": {"name": scope}, "metrics": metrics}]}]}


def main():
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", NAME, "-p", f"{PORT}:5080",
                    "-e", "ZO_ROOT_USER_EMAIL=root@example.com", "-e", "ZO_ROOT_USER_PASSWORD=Complexpass#123",
                    "-e", "ZO_TELEMETRY=false", "-e", "ZO_MMDB_DISABLE_DOWNLOAD=true",
                    "-e", "ZO_MODEL_PRICING_ENABLED=false", "-e", "ZO_DB_MONITORING_ENABLED=true", IMG],
                   check=True, capture_output=True)
    try:
        return run()
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)


def run():
    for _ in range(90):
        try:
            if urllib.request.urlopen(BASE + "/healthz", timeout=2).status == 200:
                break
        except Exception:
            time.sleep(1)
    s, b = call("GET", "/config")
    cfg = json.loads(b)
    print("config keys with db/monitor:", {k: v for k, v in cfg.items() if "db" in k or "monitor" in k})

    now = time.time_ns()
    ts = [now - i * 30 * 10**9 for i in range(10, -1, -1)]
    host_res = {"host.name": "fakehost-a", "os.type": "linux"}
    host_scope = "github.com/open-telemetry/opentelemetry-collector-contrib/receiver/hostmetricsreceiver/internal/scraper/cpuscraper"
    cpu = []
    for i, t in enumerate(ts):
        for c in ("cpu0", "cpu1"):
            cpu.append((t, {"cpu": c, "state": "idle"}, 100.0 + i * 25.0))
            cpu.append((t, {"cpu": c, "state": "user"}, 10.0 + i * 5.0))
    host_metrics = [
        gauge("system.cpu.time", cpu, "s", is_sum=True, monotonic=True),
        gauge("system.cpu.load_average.15m", [(t, {}, 0.42) for t in ts]),
        gauge("system.memory.usage", [(t, {"state": st}, v) for t in ts for st, v in
                                      (("used", 2 * 10**9), ("free", 6 * 10**9), ("cached", 10**9), ("buffered", 10**8))], "By", is_sum=True),
        gauge("system.memory.utilization", [(t, {"state": "used"}, 0.25) for t in ts]),
        gauge("system.filesystem.usage", [(t, {"device": "/dev/sda1", "mountpoint": "/", "type": "ext4", "mode": "rw", "state": st}, v)
                                          for t in ts for st, v in (("used", 30 * 10**9), ("free", 70 * 10**9))], "By", is_sum=True),
        gauge("system.network.io", [(t, {"device": "eth0", "direction": d}, 1000 * (i + 1)) for i, t in enumerate(ts) for d in ("receive", "transmit")], "By", is_sum=True, monotonic=True),
        gauge("system.disk.io", [(t, {"device": "sda", "direction": d}, 5000 * (i + 1)) for i, t in enumerate(ts) for d in ("read", "write")], "By", is_sum=True, monotonic=True),
    ]
    s, b = call("POST", "/api/default/v1/metrics", payload(host_res, host_scope, host_metrics))
    print("ingest hostmetrics:", s, b[:200])

    pg_res = {"postgresql.database.name": "fakedb", "service.instance.id": "pg-fake.internal:5432",
              "host.name": "fakehost-a"}
    pg_scope = "github.com/open-telemetry/opentelemetry-collector-contrib/receiver/postgresqlreceiver"
    pg_metrics = [
        gauge("postgresql.backends", [(t, {}, 7) for t in ts], is_sum=True),
        gauge("postgresql.connection.max", [(t, {}, 100) for t in ts]),
        gauge("postgresql.blks_hit", [(t, {}, 1000 * (i + 1)) for i, t in enumerate(ts)], is_sum=True, monotonic=True),
        gauge("postgresql.blks_read", [(t, {}, 10 * (i + 1)) for i, t in enumerate(ts)], is_sum=True, monotonic=True),
        gauge("postgresql.deadlocks", [(t, {}, 0) for t in ts], is_sum=True, monotonic=True),
        gauge("postgresql.commits", [(t, {}, 50 * (i + 1)) for i, t in enumerate(ts)], is_sum=True, monotonic=True),
        gauge("postgresql.db_size", [(t, {}, 5 * 10**7) for t in ts], "By", is_sum=True),
    ]
    s, b = call("POST", "/api/default/v1/metrics", payload(pg_res, pg_scope, pg_metrics))
    print("ingest postgresql:", s, b[:200])

    time.sleep(8)
    s, b = call("GET", "/api/default/streams?type=metrics")
    names = sorted(x["name"] for x in json.loads(b).get("list", []))
    print("metric streams:", names)
    s, b = call("GET", "/api/default/streams?type=traces")
    print("trace streams:", [x["name"] for x in json.loads(b).get("list", [])] if s == 200 else (s, b[:200]))
    for st in ("system_cpu_load_average_15m", "postgresql_backends"):
        s, b = call("GET", f"/api/default/streams/{st}/schema?type=metrics")
        if s == 200:
            print(f"schema {st}:", sorted(f["name"] for f in json.loads(b).get("schema", [])))

    sel = 'instrumentation_library_name!~".*instrumentation.system_metrics.*"'
    host_list_q = f"count by (host_name, os_type, k8s_node_name) (last_over_time(system_cpu_load_average_15m{{{sel}}}[10m]))"
    cpu_q = (f'100 * (1 - sum by (host_name)(irate(system_cpu_time{{state="idle",{sel}}}[5m])) '
             f'/ sum by (host_name)(irate(system_cpu_time{{{sel}}}[5m])))')
    disk_q = (f'100 * max by (host_name)(sum by (host_name, mountpoint)(system_filesystem_usage{{state="used",device!~"/dev/loop.*|tmpfs|nsfs|squashfs|overlay",mountpoint!~"/boot.*|/efi.*",{sel}}}) '
              f'/ sum by (host_name, mountpoint)(system_filesystem_usage{{device!~"/dev/loop.*|tmpfs|nsfs|squashfs|overlay",mountpoint!~"/boot.*|/efi.*",{sel}}}))')
    q_end = now // 10**9
    host_ok = False
    for label, q in (("hosts list", host_list_q), ("cpu %", cpu_q), ("disk %", disk_q),
                     ("memory", f"system_memory_usage{{{sel}}}")):
        s, b = call("GET", "/api/default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": q_end}))
        res = json.loads(b).get("data", {}).get("result", []) if s == 200 else []
        print(f"promql {label}: {s} {len(res)} series", [(r.get("metric"), r.get("value")) for r in res][:4] or b[:200])
        if label == "hosts list":
            host_ok = any(r.get("metric", {}).get("host_name") == "fakehost-a" and r["metric"].get("os_type") == "linux" for r in res)

    rng = {"start_time": (now - 3600 * 10**9) // 1000, "end_time": (now + 60 * 10**9) // 1000}
    qs = urllib.parse.urlencode(rng)
    db_rows = 0
    for ep in ("databases", "instances", "instance_metrics", "queries", "server_queries", "server_samples", "badges"):
        s, b = call("GET", f"/api/default/db_monitoring/{ep}?{qs}")
        print(f"db_monitoring/{ep}: {s} {b[:400]}")
        if ep == "databases" and s == 200:
            db_rows = len(json.loads(b).get("hits") or [])

    print(f"\nRESULT hosts_list_has_host={host_ok} databases_rows={db_rows}")
    return 0 if host_ok and db_rows > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
