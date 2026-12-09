"""openobserve-metrics-dashboards R2 follow-up: does OpenObserve Enterprise v1.2.0
answer PromQL for metric names with capital letters (node_memory_MemTotal_bytes,
SeaweedFS_*) after Prometheus v3.2.1 remote_write?

Local docker only. node-exporter's textfile collector serves invented
SeaweedFS_* samples. Exits 0 only when the dashboards' mixed-case expressions
return data as written; prints what the streams are called and whether the
lowercase name or a case-insensitive __name__ regex finds them.
"""

import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N = "spkc-net", "spkc-pg", "spkc-fga", "spkc-o2"
NODEN, PROMN = "spkc-node", "spkc-prom"
PORT, FGA_PORT, PROM_PORT = 15392, 18392, 19392
BASE = f"http://127.0.0.1:{PORT}"
PBASE = f"http://127.0.0.1:{PROM_PORT}"
DIR = "/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics/casecfg"
TEXTFILE = """SeaweedFS_volumeServer_volumes{collection="",type="volume"} 7
SeaweedFS_s3_request_total{type="GET",code="200",bucket="bkt-alpha"} 41
SeaweedFS_s3_request_total{type="PUT",code="403",bucket="bkt-alpha"} 2
SeaweedFS_s3_bucket_size_bytes{bucket="bkt-alpha"} 123456
"""


def cleanup():
    sh("docker", "rm", "-f", PROMN, NODEN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def q(expr, end, start=None):
    if start is None:
        p = {"query": expr, "time": int(end)}
        path = "/api/default/prometheus/api/v1/query"
    else:
        p = {"query": expr, "start": int(start), "end": int(end), "step": "30s"}
        path = "/api/default/prometheus/api/v1/query_range"
    s, b = call(BASE, "GET", path + "?" + urllib.parse.urlencode(p), ROOT)
    try:
        res = json.loads(b)["data"]["result"]
        names = sorted({r["metric"].get("__name__", "") for r in res})
        return s, len(res), names
    except Exception:
        return s, None, b[:200]


def main():
    cleanup()
    os.makedirs(f"{DIR}/text", exist_ok=True)
    with open(f"{DIR}/text/seaweed.prom", "w") as f:
        f.write(TEXTFILE)
    sh("docker", "network", "create", NET)
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "O2_OPENFGA_ENABLED": "true",
           "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "prometheus"})
    _, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next(t["token"] for t in json.loads(b)["data"] if t["name"] == "prometheus")
    with open(f"{DIR}/o2token", "w") as f:
        f.write(token)
    with open(f"{DIR}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 15s
scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["{NODEN}:9100"]
remote_write:
  - url: http://{O2N}:5080/api/default/prometheus/api/v1/write
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/o2token
""")
    sh("docker", "run", "-d", "--name", NODEN, "--network", NET, "-v", f"{DIR}/text:/text:ro",
       "quay.io/prometheus/node-exporter:v1.8.2", "--collector.textfile.directory=/text")
    sh("docker", "run", "-d", "--name", PROMN, "--network", NET, "-p", f"{PROM_PORT}:9090",
       "-v", f"{DIR}:/etc/prometheus:ro", "docker.io/prom/prometheus:v3.2.1",
       "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus")
    wait_http(f"{PBASE}/-/ready", "prometheus", PROMN)
    t0 = time.time()
    time.sleep(120)
    end = time.time()

    s, b = call(BASE, "GET", "/api/default/streams?type=metrics", ROOT)
    names = [x["name"] for x in json.loads(b).get("list", [])]
    for key in ("memtotal", "memavailable", "seaweedfs"):
        print(f"streams matching '{key}' (case-insensitive):", sorted(n for n in names if key in n.lower()))
    s, b = call(BASE, "GET", "/api/v1/query?" + urllib.parse.urlencode(
        {"query": "SeaweedFS_volumeServer_volumes"}))
    print("prometheus itself has SeaweedFS_volumeServer_volumes:", s, b[:160])

    as_written = ['node_memory_MemTotal_bytes{job="node"}',
                  'node_memory_MemTotal_bytes{job="node"} - node_memory_MemAvailable_bytes{job="node"}',
                  'sum(SeaweedFS_volumeServer_volumes)',
                  'sum by (code) (rate(SeaweedFS_s3_request_total{code!~"2.."}[5m]))',
                  'sum by (bucket) (SeaweedFS_s3_bucket_size_bytes)']
    variants = ['node_memory_memtotal_bytes{job="node"}',
                'node_memory_memtotal_bytes{job="node"} - node_memory_memavailable_bytes{job="node"}',
                'sum(seaweedfs_volumeserver_volumes)',
                'sum by (code) (rate(seaweedfs_s3_request_total{code!~"2.."}[5m]))',
                '{__name__="node_memory_MemTotal_bytes"}',
                '{__name__=~"(?i)node_memory_memtotal_bytes"}',
                'node_cpu_seconds_total{mode="idle"}']
    ok = True
    for expr in as_written + variants:
        si, ni, nm = q(expr, end)
        sr, nr, _ = q(expr, end, t0)
        tag = "AS-WRITTEN" if expr in as_written else "variant"
        print(f"{tag:10} instant {si} series={ni} names={nm} | range {sr} series={nr} :: {expr}", flush=True)
        if expr in as_written and not ni:
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)
