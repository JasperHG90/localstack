"""openobserve-metrics-dashboards R1, local docker only, no real data.

Prometheus v3.2.1 remote_write delivers to OpenObserve Enterprise v1.2.0's
/api/default/prometheus/api/v1/write with an org ingestion token (o2oi_) as
basic_auth password; the token gets 401 on PromQL query, query_range, series
and label values; Prometheus survives a 120 s OpenObserve outage without a
restart and backfills. Exits 0 only when every check holds.
"""

import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N = "spka-net", "spka-pg", "spka-fga", "spka-o2"
NODEN, PROMN = "spka-node", "spka-prom"
PORT, FGA_PORT, PROM_PORT = 15401, 18401, 19401
BASE = f"http://127.0.0.1:{PORT}"
PBASE = f"http://127.0.0.1:{PROM_PORT}"
CONF_DIR = "/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/r1conf"
ok = []


def chk(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:300]}", flush=True)


def cleanup():
    sh("docker", "rm", "-f", PROMN, NODEN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def promsum(q):
    s, b = call(PBASE, "GET", "/api/v1/query?" + urllib.parse.urlencode({"query": q}))
    try:
        return sum(float(r["value"][1]) for r in json.loads(b)["data"]["result"])
    except Exception:
        return None


def o2(path, who=ROOT, params=None):
    if params:
        path += "?" + urllib.parse.urlencode(params)
    return call(BASE, "GET", path, who)


def queue():
    return {k: promsum(q) for k, q in {
        "sent": "prometheus_remote_storage_samples_total",
        "failed": "prometheus_remote_storage_samples_failed_total",
        "dropped": "prometheus_remote_storage_samples_dropped_total",
        "pending": "prometheus_remote_storage_samples_pending",
        "ts_in": "prometheus_remote_storage_highest_timestamp_in_seconds",
        "ts_sent": "prometheus_remote_storage_queue_highest_sent_timestamp_seconds",
    }.items()}


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "ZO_MAX_FILE_RETENTION_TIME": "60",
           "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)

    s, b = call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "prometheus"})
    chk("root mints ingestion token", s == 200, s)
    s, b = o2("/api/default/ingestion-tokens")
    token = next((t["token"] for t in json.loads(b).get("data", []) if t.get("name") == "prometheus"), "")
    chk("token is o2oi_...", token.startswith("o2oi_"), token[:5])

    os.makedirs(CONF_DIR, exist_ok=True)
    with open(f"{CONF_DIR}/o2token", "w") as f:
        f.write(token)
    with open(f"{CONF_DIR}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 15s
scrape_configs:
  - job_name: prometheus
    static_configs: [{{targets: ["127.0.0.1:9090"]}}]
  - job_name: node
    static_configs: [{{targets: ["{NODEN}:9100"]}}]
remote_write:
  - url: http://{O2N}:5080/api/default/prometheus/api/v1/write
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/o2token
""")
    sh("docker", "run", "-d", "--name", NODEN, "--network", NET, "quay.io/prometheus/node-exporter:v1.8.2")
    sh("docker", "run", "-d", "--name", PROMN, "--network", NET, "-p", f"{PROM_PORT}:9090",
       "-v", f"{CONF_DIR}:/etc/prometheus:ro", "docker.io/prom/prometheus:v3.2.1",
       "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus")
    wait_http(f"{PBASE}/-/ready", "prometheus", PROMN)
    print("prometheus:", sh("docker", "exec", PROMN, "prometheus", "--version").splitlines()[0], flush=True)
    time.sleep(90)

    q1 = queue()
    print("queue after 90s:", q1, flush=True)
    chk("remote_write sent samples, none failed", (q1["sent"] or 0) > 0 and q1["failed"] == 0, q1)
    now = time.time()
    s, b = o2("/api/default/prometheus/api/v1/query", params={"query": 'up{job="node"}', "time": int(now)})
    chk("root PromQL query sees remote-written up", s == 200 and '"result":[{' in b.replace(" ", ""), f"{s} {b[:160]}")

    tok = ("prometheus", token)
    for name, path, params in (
        ("query", "/api/default/prometheus/api/v1/query", {"query": "up", "time": int(now)}),
        ("query_range", "/api/default/prometheus/api/v1/query_range",
         {"query": "up", "start": int(now - 300), "end": int(now), "step": "30s"}),
        ("series", "/api/default/prometheus/api/v1/series", {"match[]": "up"}),
        ("label values", "/api/default/prometheus/api/v1/label/job/values", None),
    ):
        s, b = o2(path, tok, params)
        chk(f"token: PromQL {name} 401", s == 401, f"{s} {b[:100]}")

    print("--- outage: openobserve stopped for 120s", flush=True)
    sh("docker", "stop", O2N)
    down_at = time.time()
    time.sleep(120)
    s, _ = call(PBASE, "GET", "/-/ready")
    state = sh("docker", "inspect", "-f", "{{.State.Running}} {{.RestartCount}}", PROMN).strip()
    q2 = queue()
    lag = (q2["ts_in"] or 0) - (q2["ts_sent"] or 0)
    print("queue while down:", q2, flush=True)
    chk("prometheus ready, running, 0 restarts while openobserve down",
        s == 200 and state == "true 0", f"ready={s} running/restarts={state}")
    chk("backlog held: send lag > 60s, 0 dropped", lag > 60 and q2["dropped"] == 0, f"lag={lag:.0f}s")
    sh("docker", "start", O2N)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    up_at = time.time()
    caught = None
    for i in range(36):
        time.sleep(5)
        q3 = queue()
        if q3["ts_in"] and q3["ts_sent"] and q3["ts_in"] - q3["ts_sent"] < 45:
            caught = (i + 1) * 5
            break
    chk("queue drains after openobserve returns", caught is not None, f"{caught}s, {q3}")
    time.sleep(20)
    win = int(up_at - down_at) - 10
    s, b = o2("/api/default/prometheus/api/v1/query",
              params={"query": f'count_over_time(up{{job="node"}}[{win}s])', "time": int(up_at - 5)})
    try:
        n = float(json.loads(b)["data"]["result"][0]["value"][1])
    except Exception:
        n = 0
    chk("outage window backfilled (raw samples scraped while down)", n >= 6,
        f"{n:.0f} samples in the {win}s before restart, 15s scrape; {s} {b[:120]}")
    state = sh("docker", "inspect", "-f", "{{.State.Running}} {{.RestartCount}}", PROMN).strip()
    chk("prometheus never restarted", state == "true 0", state)
    print(f"R1: {sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)
