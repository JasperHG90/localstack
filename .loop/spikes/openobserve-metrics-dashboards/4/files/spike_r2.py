"""openobserve-metrics-dashboards R2 as revised, local docker only, invented data.

Reads every PromQL expr from deployments/infrastructure/services/grafana/
{cluster-overview,nomad,seaweedfs}.json (Loki targets skipped), substitutes the
Grafana variables, lowercases metric names (label names and values unchanged)
and runs each on OpenObserve Enterprise v1.2.0's query_range. Prometheus
v3.2.1 remote-writes node-exporter metrics plus invented SeaweedFS_* and
nomad_* samples from the textfile collector, and also scrapes the exporter as
jobs "nomad" and "seaweedfs" so up{job=...} panels have series.

Ground truth for "the metric is present": Prometheus answers the original,
as-written expr with data. Exits 0 only when no expr errors on OpenObserve and
every expr with data in Prometheus also has data in OpenObserve.
"""

import json
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N = "spkb-net", "spkb-pg", "spkb-fga", "spkb-o2"
NODEN, PROMN = "spkb-node", "spkb-prom"
PORT, FGA_PORT, PROM_PORT = 15402, 18402, 19402
BASE = f"http://127.0.0.1:{PORT}"
PBASE = f"http://127.0.0.1:{PROM_PORT}"
DIR = "/tmp/claude-1000/s/894204347013/scratchpad/spike-metrics2/r2conf"
DASHES = ("cluster-overview", "nomad", "seaweedfs")
VARS = {"$exported_job": ".*", "$task_group": ".*", "$node_class": ".*"}
INGEST_S = 210

JOBS = ["vault", "redis"]
NOMAD_GAUGES = ["nomad_client_allocs_running", "nomad_client_allocs_pending",
                "nomad_client_allocs_failed", "nomad_client_allocs_terminal",
                "nomad_client_allocs_oom_killed", "nomad_client_allocs_restart",
                "nomad_client_allocs_cpu_total_percent_value",
                "nomad_client_allocs_memory_cache_value", "nomad_client_allocs_memory_rss_value"]


def textfile(tick):
    """Invented samples; counters grow with tick so rate() and increase() are non-zero."""
    out = []
    for i, j in enumerate(JOBS):
        lab = f'exported_job="{j}",task_group="grp-{j}",task="tsk-{j}",node_class="cls-{i}"'
        for m in NOMAD_GAUGES:
            out.append(f"{m}{{{lab}}} {tick + i + 1}")
    out += [f"nomad_raft_leader_lastContact {20 + tick % 5}",
            f"nomad_nomad_blocked_evals_total_blocked {tick % 3}",
            f"nomad_nomad_eval_waiting {tick % 2}",
            'SeaweedFS_volumeServer_volumes{collection="",type="volume"} 7',
            "SeaweedFS_volumeServer_disk_error_status 0",
            "SeaweedFS_s3_in_flight_requests 3"]
    for b in ("bkt-alpha", "bkt-beta"):
        out += [f'SeaweedFS_s3_bucket_size_bytes{{bucket="{b}"}} {1000 * (tick + 1)}',
                f'SeaweedFS_s3_bucket_object_count{{bucket="{b}"}} {10 + tick}',
                f'SeaweedFS_s3_bucket_traffic_sent_bytes_total{{bucket="{b}"}} {500 * tick}',
                f'SeaweedFS_s3_bucket_traffic_received_bytes_total{{bucket="{b}"}} {300 * tick}']
    for t, code in (("GET", "200"), ("PUT", "403")):
        out.append(f'SeaweedFS_s3_request_total{{type="{t}",code="{code}"}} {5 * tick}')
        for le, frac in (("0.01", 0.5), ("0.1", 0.9), ("1", 1.0), ("+Inf", 1.0)):
            out.append(f'SeaweedFS_s3_request_seconds_bucket{{type="{t}",le="{le}"}} {int(10 * tick * frac)}')
    return "\n".join(out) + "\n"


def write_textfile(tick):
    with open(f"{DIR}/text/fake.prom.tmp", "w") as f:
        f.write(textfile(tick))
    os.replace(f"{DIR}/text/fake.prom.tmp", f"{DIR}/text/fake.prom")


def exprs():
    found = []
    for d in DASHES:
        def walk(o, ds=None):
            if isinstance(o, dict):
                ds = o.get("datasource", ds)
                e = o.get("expr")
                if isinstance(e, str) and (ds or {}).get("type") != "loki":
                    found.append((d, e))
                for v in o.values():
                    walk(v, ds)
            elif isinstance(o, list):
                for v in o:
                    walk(v, ds)
        walk(json.load(open(f"deployments/infrastructure/services/grafana/{d}.json")))
    seen, out = set(), []
    for d, e in found:
        for k, v in VARS.items():
            e = e.replace(k, v)
        if e not in seen:
            seen.add(e)
            out.append((d, e))
    return out


def lower_metrics(expr):
    """Lowercase metric-name identifiers outside quoted strings; labels keep their case."""
    parts = re.split(r'("(?:[^"\\]|\\.)*")', expr)
    return "".join(p if p.startswith('"') else
                   re.sub(r"\b(?:SeaweedFS|nomad|node)_\w+", lambda m: m.group(0).lower(), p)
                   for p in parts)


def cleanup():
    sh("docker", "rm", "-f", PROMN, NODEN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def series(base, path, params, who=None):
    s, b = call(base, "GET", path + "?" + urllib.parse.urlencode(params), who)
    try:
        j = json.loads(b)
        if s != 200 or j.get("status") not in (None, "success"):
            return None, f"{s} {j.get('error') or j.get('message') or b[:160]}"
        return len(j["data"]["result"]), ""
    except Exception:
        return None, f"{s} {b[:160]}"


def main():
    cleanup()
    os.makedirs(f"{DIR}/text", exist_ok=True)
    write_textfile(0)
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
    tgt = f'static_configs: [{{targets: ["{NODEN}:9100"]}}]'
    with open(f"{DIR}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 15s
scrape_configs:
  - job_name: prometheus
    static_configs: [{{targets: ["127.0.0.1:9090"]}}]
  - job_name: node
    {tgt}
  - job_name: nomad
    {tgt}
  - job_name: seaweedfs
    {tgt}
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
    for tick in range(1, INGEST_S // 15 + 1):
        time.sleep(15)
        write_textfile(tick)
    time.sleep(30)
    end = time.time()

    s, b = call(BASE, "GET", "/api/default/streams?type=metrics", ROOT)
    names = {x["name"] for x in json.loads(b).get("list", [])}
    print("streams for invented names:",
          sorted(n for n in names if n.startswith(("seaweedfs_", "nomad_"))), flush=True)

    rows, bad = [], 0
    for d, e in exprs():
        low = lower_metrics(e)
        pn, perr = series(PBASE, "/api/v1/query", {"query": e, "time": int(end)})
        on, oerr = series(BASE, "/api/default/prometheus/api/v1/query_range",
                          {"query": low, "start": int(t0), "end": int(end), "step": "30s"}, ROOT)
        if on is None:
            cls = "error"
        elif on:
            cls = "ok-data"
        elif not pn:
            cls = "ok-empty-absent"
        else:
            cls = "FAIL-empty-present"
        bad += cls in ("error", "FAIL-empty-present")
        rows.append((cls, d, low, on, pn, oerr or perr))
    print(f"{'class':19} {'dash':16} o2/prom series  expr (as sent to OpenObserve)")
    for cls, d, low, on, pn, err in rows:
        print(f"{cls:19} {d:16} {on!s:>3}/{pn!s:<3}  {low}  {err}", flush=True)
    counts = {c: sum(r[0] == c for r in rows) for c in
              ("ok-data", "ok-empty-absent", "error", "FAIL-empty-present")}
    print("summary:", len(rows), "exprs", counts)
    mem = [r for r in rows if "node_memory_mem" in r[2]]
    print("node_memory_* panels:", [(r[0], r[2]) for r in mem])
    return 0 if bad == 0 and len(mem) >= 2 and all(r[0] == "ok-data" for r in mem) else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)
