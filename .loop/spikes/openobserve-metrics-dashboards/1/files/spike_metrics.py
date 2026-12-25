"""openobserve-metrics-dashboards R1 and R2, local docker only, no real data.

R1: Prometheus v3.2.1 remote_write delivers to OpenObserve Enterprise v1.2.0
with Basic auth whose password is an org ingestion token (o2oi_...); the token
gets 401 on PromQL query and search; Prometheus queues and survives while
OpenObserve is down.
R2: every PromQL expr from the three Grafana dashboards runs on OpenObserve's
query_range (root) after ~10 minutes of ingest.

Exit code is a bitmask: 0 both risks do not hold, 1 R1 holds, 2 R2 holds.
"""

import json
import os
import subprocess
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, logs, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N = "spkm-net", "spkm-pg", "spkm-fga", "spkm-o2"
NODEN, PROMN = "spkm-node", "spkm-prom"
PORT, FGA_PORT, PROM_PORT = 15391, 18391, 19391
BASE = f"http://127.0.0.1:{PORT}"
PBASE = f"http://127.0.0.1:{PROM_PORT}"
PROM_IMG = "docker.io/prom/prometheus:v3.2.1"
NODE_IMG = "quay.io/prometheus/node-exporter:v1.8.2"
INGEST_MIN = float(os.environ.get("INGEST_MIN", "10"))
CONF_DIR = "/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/promconf"
r1, r2 = [], []

DASH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exprs.json")


def chk(bucket, name, ok, detail=""):
    bucket.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:300]}", flush=True)


def cleanup():
    sh("docker", "rm", "-f", PROMN, NODEN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def mem(container):
    return sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", container,
              check=False).strip()


def promq(q):
    s, b = call(PBASE, "GET", "/api/v1/query?" + urllib.parse.urlencode({"query": q}))
    try:
        return {tuple(sorted(r["metric"].items())): float(r["value"][1])
                for r in json.loads(b)["data"]["result"]}
    except Exception:
        return {"error": f"{s} {b[:200]}"}


def promsum(q):
    v = promq(q)
    return sum(x for x in v.values() if isinstance(x, float)) if "error" not in v else v


def o2(path, who=ROOT, params=None, method="GET", body=None):
    if params:
        path += "?" + urllib.parse.urlencode(params)
    return call(BASE, method, path, who, body)


def write_prom_conf(token):
    os.makedirs(CONF_DIR, exist_ok=True)
    conf = f"""
global:
  scrape_interval: 30s
  evaluation_interval: 30s
  external_labels:
    cluster: spike
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
  - job_name: node
    static_configs:
      - targets: ["{NODEN}:9100"]
        labels: {{node: spikenode}}
remote_write:
  - url: http://{O2N}:5080/api/default/prometheus/api/v1/write
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/o2token
"""
    with open(f"{CONF_DIR}/prometheus.yml", "w") as f:
        f.write(conf)
    with open(f"{CONF_DIR}/o2token", "w") as f:
        f.write(token)
    os.chmod(f"{CONF_DIR}/o2token", 0o644)


def queue_state():
    return {k: promsum(q) for k, q in {
        "samples_sent": "prometheus_remote_storage_samples_total",
        "samples_failed": "prometheus_remote_storage_samples_failed_total",
        "samples_retried": "prometheus_remote_storage_samples_retried_total",
        "samples_dropped": "prometheus_remote_storage_samples_dropped_total",
        "pending": "prometheus_remote_storage_samples_pending",
        "bytes_sent": "prometheus_remote_storage_bytes_total",
        "highest_ts_in": "prometheus_remote_storage_highest_timestamp_in_seconds",
        "highest_ts_sent": "prometheus_remote_storage_queue_highest_sent_timestamp_seconds",
        "shards": "prometheus_remote_storage_shards",
        "prom_rss_bytes": 'process_resident_memory_bytes{job="prometheus"}',
    }.items()}


def range_query(expr, start, end, who=ROOT):
    return o2("/api/default/prometheus/api/v1/query_range", who,
              {"query": expr, "start": int(start), "end": int(end), "step": "30s"})


def classify(s, b):
    try:
        j = json.loads(b)
    except Exception:
        return "error", f"{s} {b[:200]}"
    if s != 200 or j.get("status") not in (None, "success"):
        return "error", f"{s} {j.get('error') or j.get('message') or b[:200]}"
    res = (j.get("data") or {}).get("result") or []
    pts = sum(len(r.get("values", [])) for r in res)
    return ("ok-data" if res else "ok-empty"), f"series={len(res)} points={pts}"


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
           "ZO_DATA_DIR": "/data", "ZO_TELEMETRY": "false",
           "ZO_MAX_FILE_RETENTION_TIME": "60", "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    print("openobserve mem idle:", mem(O2N), flush=True)

    s, b = o2("/api/default/ingestion-tokens", method="POST", body={"name": "prometheus"})
    chk(r1, "root mints ingestion token 'prometheus'", s == 200, f"{s} {b[:40]}")
    s, b = o2("/api/default/ingestion-tokens")
    token = next((t["token"] for t in json.loads(b).get("data", []) if t.get("name") == "prometheus"), "")
    chk(r1, "token reads back as o2oi_...", token.startswith("o2oi_"), token[:5])

    sh("docker", "run", "-d", "--name", NODEN, "--network", NET, NODE_IMG)
    write_prom_conf(token)
    sh("docker", "run", "-d", "--name", PROMN, "--network", NET, "-p", f"{PROM_PORT}:9090",
       "-v", f"{CONF_DIR}:/etc/prometheus:ro", PROM_IMG,
       "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus")
    wait_http(f"{PBASE}/-/ready", "prometheus", PROMN)
    t0 = time.time()
    print("prometheus:", sh("docker", "exec", PROMN, "prometheus", "--version").splitlines()[0], flush=True)

    time.sleep(150)
    print("targets up:", promq("up"), flush=True)
    q1 = queue_state()
    print("queue after 150s:", q1, flush=True)
    chk(r1, "remote_write sent samples, none failed",
        isinstance(q1["samples_sent"], float) and q1["samples_sent"] > 0 and q1["samples_failed"] == 0,
        q1)
    s, b = o2("/api/default/streams", params={"type": "metrics"})
    streams = [x["name"] for x in json.loads(b).get("list", [])] if s == 200 else []
    print(f"metric streams: {len(streams)}, e.g. {sorted(streams)[:8]}", flush=True)
    chk(r1, "metric streams appear (node_* and prometheus_*)",
        any(n.startswith("node_") for n in streams) and any(n.startswith("prometheus_") for n in streams),
        len(streams))
    now = time.time()
    s, b = o2("/api/default/prometheus/api/v1/query", params={"query": 'up{job="node"}', "time": int(now)})
    chk(r1, "root PromQL instant query returns data", s == 200 and '"result":[{' in b.replace(" ", ""), f"{s} {b[:200]}")

    tok = ("prometheus", token)
    s, b = o2("/api/default/prometheus/api/v1/query", tok, {"query": "up", "time": int(now)})
    chk(r1, "token: PromQL query 401", s == 401, f"{s} {b[:120]}")
    s, b = range_query("up", now - 300, now, tok)
    chk(r1, "token: PromQL query_range 401", s == 401, f"{s} {b[:120]}")
    s, b = o2("/api/default/prometheus/api/v1/series", tok, {"match[]": "up"})
    chk(r1, "token: series 401", s == 401, f"{s} {b[:120]}")
    s, b = o2("/api/default/prometheus/api/v1/label/job/values", tok)
    chk(r1, "token: label values 401", s == 401, f"{s} {b[:120]}")
    now_us = int(now * 1e6)
    s, b = o2("/api/default/_search", tok, {"type": "metrics"}, "POST",
              {"query": {"sql": 'SELECT * FROM "up"', "start_time": now_us - 600_000_000,
                         "end_time": now_us, "from": 0, "size": 5}})
    chk(r1, "token: SQL _search on metrics 401", s == 401, f"{s} {b[:120]}")
    s, b = o2("/api/default/streams", tok, {"type": "metrics"})
    chk(r1, "token: list streams 401", s == 401, f"{s} {b[:120]}")

    print("--- outage: stop openobserve for 120s", flush=True)
    sh("docker", "stop", O2N)
    down_at = time.time()
    peak_pending = 0
    for _ in range(12):
        time.sleep(10)
        p = promsum("prometheus_remote_storage_samples_pending")
        if isinstance(p, float):
            peak_pending = max(peak_pending, p)
    s, _ = call(PBASE, "GET", "/-/ready")
    running = sh("docker", "inspect", "-f", "{{.State.Running}} restarts={{.RestartCount}}", PROMN).strip()
    q2 = queue_state()
    print("queue while down:", q2, "peak pending", peak_pending, flush=True)
    chk(r1, "prometheus ready and running while openobserve down", s == 200 and running.startswith("true"),
        f"{s} {running}")
    lag = q2["highest_ts_in"] - q2["highest_ts_sent"] if isinstance(q2["highest_ts_in"], float) else None
    chk(r1, "prometheus holds the backlog (send lag grows, nothing dropped)",
        lag is not None and lag > 60 and q2["samples_dropped"] == 0, f"lag={lag}s")
    plog = logs(PROMN)
    print("prometheus log lines on remote write errors:",
          len([l for l in plog.splitlines() if "remote" in l.lower() and ("err" in l.lower() or "retry" in l.lower())]))
    sh("docker", "start", O2N)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    up_at = time.time()
    caught = None
    for i in range(36):
        time.sleep(5)
        q3 = queue_state()
        if isinstance(q3["highest_ts_sent"], float) and q3["highest_ts_in"] - q3["highest_ts_sent"] < 45:
            caught = i * 5 + 5
            break
    print("queue after restart:", q3, flush=True)
    chk(r1, "queue drains after openobserve returns", caught is not None, f"caught up in {caught}s")
    time.sleep(20)
    s, b = range_query('up{job="node"}', down_at - 60, up_at + 10)
    vals = [v for r in json.loads(b).get("data", {}).get("result", []) for v in r.get("values", [])] if s == 200 else []
    print(f"up{{job=node}} points across outage window ({int(up_at - down_at)}s down, step 30s): {len(vals)}",
          [int(v[0]) - int(down_at) for v in vals], flush=True)
    gap_points = [v for v in vals if down_at + 15 < int(v[0]) < up_at - 15]
    chk(r1, "samples scraped during the outage were backfilled", len(gap_points) >= 2, len(gap_points))

    wait = t0 + INGEST_MIN * 60 - time.time()
    if wait > 0:
        print(f"--- ingesting {int(wait)}s more", flush=True)
        time.sleep(wait)

    print("--- R2 queries (root, query_range over the ingest window, step 30s)", flush=True)
    end = time.time()
    exprs = json.load(open(DASH))
    funcs = set()
    rows = []
    for e in exprs:
        expr = e["expr"]
        for var, val in (("$exported_job", ".*"), ("$task_group", ".*"), ("$node_class", ".*")):
            expr = expr.replace(var, val)
        s, b = range_query(expr, t0, end)
        cls, detail = classify(s, b)
        local = e["local"]
        rows.append((e["dash"], expr, cls, detail))
        print(f"{cls:9} [{e['dash']}] {expr}  -> {detail}", flush=True)
        if cls == "error":
            chk(r2, f"query runs: {expr}", False, detail)
        elif local and cls != "ok-data":
            chk(r2, f"query has data (metrics exist locally): {expr}", False, detail)
        else:
            r2.append(True)
    print("--- diagnostics for vector-vector binary ops", flush=True)
    for expr in ('node_memory_MemTotal_bytes{job="node"}', 'node_memory_MemAvailable_bytes{job="node"}',
                 'node_memory_MemTotal_bytes{job="node"} - 0',
                 'node_memory_MemTotal_bytes{job="node"} - on(instance, job) node_memory_MemAvailable_bytes{job="node"}',
                 'node_memory_MemTotal_bytes{job="node"} - ignoring(__name__) node_memory_MemAvailable_bytes{job="node"}',
                 'sum(node_memory_MemTotal_bytes{job="node"}) - sum(node_memory_MemAvailable_bytes{job="node"})',
                 'node_filesystem_avail_bytes{job="node"} / node_filesystem_size_bytes{job="node"}',
                 'prometheus_tsdb_head_series / prometheus_tsdb_head_chunks'):
        s, b = range_query(expr, t0, end)
        cls, detail = classify(s, b)
        print(f"diag {cls:9} {expr} -> {detail}", flush=True)
        s, b = o2("/api/default/prometheus/api/v1/query", params={"query": expr, "time": int(end)})
        print(f"     instant: {s} {b[:300]}", flush=True)
    for name, matcher in (("exported_job", "nomad_client_allocs_running"), ("job", "up")):
        s, b = o2(f"/api/default/prometheus/api/v1/label/{name}/values", params={"match[]": matcher,
                  "start": int(t0), "end": int(end)})
        print(f"label values {name} (match {matcher}): {s} {b[:200]}", flush=True)
        chk(r2, f"label values API answers for {name}", s == 200, s)
    s, b = o2("/api/default/prometheus/api/v1/series", params={"match[]": 'up{job="node"}',
              "start": int(t0), "end": int(end)})
    chk(r2, "series API answers", s == 200, f"{s} {b[:150]}")

    print("--- load", flush=True)
    q4 = queue_state()
    print("queue final:", q4)
    print("prometheus head series:", promq("prometheus_tsdb_head_series"))
    print("samples appended/s (5m):", promq("rate(prometheus_tsdb_head_samples_appended_total[5m])"))
    print("series per job:", promq("count by (job) ({__name__=~'.+'})"))
    print("samples scraped per job per scrape:", promq("sum by (job) (scrape_samples_scraped)"))
    s, b = o2("/api/default/streams", params={"type": "metrics"})
    tot = {"doc_num": 0, "storage_size": 0, "compressed_size": 0, "streams": 0}
    for x in json.loads(b).get("list", []):
        st = x.get("stats", {})
        tot["streams"] += 1
        for k in ("doc_num", "storage_size", "compressed_size"):
            tot[k] += st.get(k, 0) or 0
    print("openobserve metric stream stats (sizes in MB):", tot)
    s, b = o2("/api/default/summary")
    print("org summary:", s, b[:600])
    print("openobserve mem after ingest+queries:", mem(O2N))
    print("prometheus mem:", mem(PROMN))
    print("R1:", f"{sum(r1)}/{len(r1)}", "R2:", f"{sum(r2)}/{len(r2)}")
    return (0 if all(r1) else 1) | (0 if all(r2) else 2)


if __name__ == "__main__":
    try:
        code = main()
    finally:
        if os.environ.get("KEEP") != "1":
            cleanup()
    sys.exit(code)
