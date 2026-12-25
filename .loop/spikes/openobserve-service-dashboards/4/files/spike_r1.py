"""openobserve-service-dashboards R1, local docker only, invented data.

Does OpenObserve Enterprise v1.2.0's PromQL give the same answers as Prometheus
v3.2.1 for clamp_min, `or vector(0)`, topk, `time() - x`, increase[24h],
avg_over_time[14d], `== 0` filters and histogram_quantile over thinned buckets?

A tiny exporter serves invented counters, gauges and a histogram (some names
mixed-case). Prometheus scrapes it every 30s and remote-writes to OpenObserve
with the production shape: keep rule on __name__ in Prometheus's case, a drop
rule on [__name__, le], metadata off, basic_auth with an o2oi_ ingestion token.
A 14-day gauge is backfilled into both sides through remote_write.

Each expr runs as an instant query and a 15-minute query_range on both sides
(OpenObserve gets lowercased metric names). Exit 0 only when every expr matches
within 1% on both query types.
"""

import json
import math
import os
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, wait_http  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NET, O2N = "spkd-net", "spkd-o2"
EXPN, PROMN = "spkd-exp", "spkd-prom"
PORT, PROM_PORT = 25877, 29877
# the shared docker disk was full: keep data in tmpfs and container logs small
LOWDISK = ["--log-opt", "max-size=2m", "--log-opt", "max-file=1"]
BASE = f"http://127.0.0.1:{PORT}"
PBASE = f"http://127.0.0.1:{PROM_PORT}"
CONF = f"{HERE}/conf"
INGEST_S = int(os.environ.get("SPK_INGEST_S", "960"))
TOL = 0.01
KEEP = ("spk_requests_total|Spk_Upstream_Latency_seconds_bucket|spk_haproxy_backend_status|"
        "spk_last_success_timestamp_seconds|Spk_Queue_Depth")
DROPPED_LE = "0.05|0.25|2.5"
HQ = "Spk_Upstream_Latency_seconds_bucket"

# name, Prometheus expr, OpenObserve expr (None: same expr, metric names lowercased)
EXPRS = [
    ("clamp_min gauge", "clamp_min(Spk_Queue_Depth, 0)", None),
    ("clamp_min ratio", 'sum(rate(spk_requests_total{status="success"}[5m])) / '
                        "clamp_min(sum(rate(spk_requests_total[5m])), 1)", None),
    ("or vector(0), left absent", 'sum(rate(spk_requests_total{status="timeout"}[5m])) or vector(0)', None),
    ("or vector(0), left present", 'sum(rate(spk_requests_total{status="error"}[5m])) or vector(0)', None),
    ("error ratio by provider", 'sum by (provider) (rate(spk_requests_total{status="error"}[5m])) / '
                                "sum by (provider) (rate(spk_requests_total[5m]))", None),
    ("topk", "topk(2, sum by (provider) (rate(spk_requests_total[5m])))", None),
    ("time() - x", "time() - spk_last_success_timestamp_seconds", None),
    ("increase[24h] by provider", "sum by (provider) (increase(spk_requests_total[24h]))", None),
    ("increase[24h] total", "sum(increase(spk_requests_total[24h]))", None),
    ("avg_over_time[14d] live gauge", "avg_over_time(Spk_Queue_Depth[14d])", None),
    ("avg_over_time[14d] backfilled", "avg_over_time(spk_retrieval_score[14d])", None),
    ("count_over_time[14d] backfilled", "count_over_time(spk_retrieval_score[14d])", None),
    ("== 0 filter", "spk_haproxy_backend_status == 0", None),
    ("count(== 0) or vector(0)", "count(spk_haproxy_backend_status == 0) or vector(0)", None),
    ("histogram_quantile thinned, by provider",
     f'histogram_quantile(0.95, sum by (le, provider) (rate({HQ}{{le!~"{DROPPED_LE}"}}[5m])))',
     f"histogram_quantile(0.95, sum by (le, provider) (rate({HQ.lower()}[5m])))"),
    ("histogram_quantile thinned, overall",
     f'histogram_quantile(0.95, sum by (le) (rate({HQ}{{le!~"{DROPPED_LE}"}}[5m])))',
     f"histogram_quantile(0.95, sum by (le) (rate({HQ.lower()}[5m])))"),
]


def lower(expr):
    return expr.replace("Spk_Queue_Depth", "spk_queue_depth").replace(HQ, HQ.lower())


# --- remote_write encoding (protobuf + snappy literal blocks, no dependencies) ---
def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def field(num, payload):
    return varint(num << 3 | 2) + varint(len(payload)) + payload


def snappy_literal(data):
    out = bytearray(varint(len(data)))
    for i in range(0, len(data), 65536):
        chunk = data[i:i + 65536]
        n = len(chunk) - 1
        if n < 60:
            out.append(n << 2)
        elif n < 256:
            out += bytes([60 << 2, n])
        else:
            out += bytes([61 << 2]) + n.to_bytes(2, "little")
        out += chunk
    return bytes(out)


def write_request(series):
    """series: list of (labels dict, [(ts_ms, value)])."""
    body = b""
    for labels, samples in series:
        ts = b"".join(field(1, field(1, k.encode()) + field(2, v.encode()))
                      for k, v in sorted(labels.items()))
        ts += b"".join(field(2, b"\x09" + struct.pack("<d", v) + b"\x10" + varint(t))
                       for t, v in samples)
        body += field(1, ts)
    return snappy_literal(body)


def push(url, payload, auth=None):
    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Content-Encoding", "snappy")
    req.add_header("Content-Type", "application/x-protobuf")
    req.add_header("X-Prometheus-Remote-Write-Version", "0.1.0")
    if auth:
        import base64
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def backfill_series(now):
    """14 days + 1 hour of an invented retrieval score every 10 minutes, ending 20 minutes ago."""
    end = now - 1200
    start = end - 14 * 86400 - 3600
    out = []
    for kind, base in (("hit_rate", 0.7), ("mrr", 0.4)):
        samples = []
        t = start + 7
        while t <= end:
            samples.append((int(t * 1000), round(base + 0.1 * math.sin(t / 86400), 6)))
            t += 600
        out.append(({"__name__": "spk_retrieval_score", "kind": kind, "job": "backfill"}, samples))
    return out


# --- queries and comparison ---
def query(base, path, params, who=None):
    s, b = call(base, "GET", path + "?" + urllib.parse.urlencode(params), who)
    try:
        j = json.loads(b)
    except Exception:
        return None, f"{s} {b[:200]}"
    if s != 200 or j.get("status") not in (None, "success"):
        return None, f"{s} {j.get('error') or j.get('message') or b[:200]}"
    d = j["data"]
    res = {}
    for r in d["result"]:
        key = tuple(sorted((k, v) for k, v in r.get("metric", {}).items() if k != "__name__"))
        vals = r.get("values") or [r["value"]]
        res[key] = {round(float(t)): float(v) for t, v in vals}
    return res, ""


def rel(a, b):
    if math.isnan(a) and math.isnan(b):
        return 0.0
    if a == b:
        return 0.0
    return abs(a - b) / max(abs(a), abs(b), 1e-9)


def compare(p, o):
    """Return (ok, max rel diff, note)."""
    if p is None or o is None:
        return False, None, "query error"
    if set(p) != set(o):
        return False, None, f"label sets differ: prom {sorted(p)} o2 {sorted(o)}"
    worst, missing = 0.0, 0
    for k in p:
        common = set(p[k]) & set(o[k])
        missing += len(set(p[k]) ^ set(o[k]))
        for t in common:
            worst = max(worst, rel(p[k][t], o[k][t]))
    note = f"{missing} timestamps on one side only" if missing else ""
    return worst <= TOL and missing == 0, worst, note


def fmt_inst(res):
    if not res:
        return "empty" if res == {} else "error"
    return "; ".join(f"{dict(k) or '{}'}={round(next(iter(v.values())), 4)}" for k, v in sorted(res.items()))


def raw(base, path, who, q, T):
    s, b = call(base, "GET", path + "?" + urllib.parse.urlencode({"query": f"{q}[20m]", "time": T}), who)
    try:
        return {tuple(sorted(r["metric"].items())): {round(float(t), 3): v for t, v in r["values"]}
                for r in json.loads(b)["data"]["result"]}
    except Exception:
        return f"{s} {b[:200]}"


def diagnostics(T):
    """Raw samples on both sides over the last 20 minutes, and remote_write counters."""
    for psel, osel in (('Spk_Queue_Depth{queue="q1"}', 'spk_queue_depth{queue="q1"}'),
                       ('spk_requests_total{provider="alpha",status="error"}',) * 2):
        p = raw(PBASE, "/api/v1/query", None, psel, T)
        o = raw(BASE, "/api/default/prometheus/api/v1/query", ROOT, osel, T)
        if not isinstance(p, dict) or not isinstance(o, dict) or len(p) != 1 or len(o) != 1:
            print("raw", psel, "prom:", p if not isinstance(p, dict) else len(p), "o2:", o if not isinstance(o, dict) else len(o))
            continue
        pv, ov = next(iter(p.values())), next(iter(o.values()))
        only_p = sorted(round(t - T) for t in set(pv) - set(ov))
        only_o = sorted(round(t - T) for t in set(ov) - set(pv))
        diffv = sorted(round(t - T) for t in set(pv) & set(ov) if float(pv[t]) != float(ov[t]))
        print(f"raw {psel} first timestamps: prom {sorted(pv)[:2]} o2 {sorted(ov)[:2]}")
        print(f"raw {psel}: prom n={len(pv)} o2 n={len(ov)}; only in prom (s before T): {only_p}; "
              f"only in o2: {only_o}; same ts different value: {diffv}", flush=True)
    for m in ("prometheus_remote_storage_samples_total", "prometheus_remote_storage_samples_failed_total",
              "prometheus_remote_storage_samples_retried_total", "prometheus_remote_storage_samples_dropped_total",
              "prometheus_remote_storage_samples_pending", "prometheus_remote_storage_highest_timestamp_in_seconds",
              "prometheus_remote_storage_queue_highest_sent_timestamp_seconds"):
        r, e = query(PBASE, "/api/v1/query", {"query": m})
        print(f"  {m}: {[next(iter(v.values())) for v in (r or {}).values()] or e}")
    s, b = call(PBASE, "GET", "/api/v1/query?" + urllib.parse.urlencode(
        {"query": 'count_over_time(up{job="spk"}[20m])', "time": T}))
    print("  prometheus scrapes of spk in last 20m:", b[:200])
    errs = [l[:220] for l in sh("docker", "logs", O2N, check=False).splitlines() if "ERROR" in l or "WARN" in l]
    print(f"  openobserve log ERROR/WARN lines: {len(errs)}", *errs[-8:], sep="\n    ", flush=True)


def cleanup():
    print("container states:", sh("docker", "inspect", "-f", "{{.Name}} {{.State.Status}} oom={{.State.OOMKilled}} "
                                  "exit={{.State.ExitCode}}", PROMN, O2N, EXPN, check=False).split("\n"), flush=True)
    plog = [l[:300] for l in subprocess.run(["docker", "logs", PROMN], capture_output=True, text=True).stderr.splitlines()
            if any(w in l.lower() for w in ("panic", "level=error", "level=warn", "fatal", "goroutine 1 "))]
    print(f"prometheus log panic/error/warn lines: {len(plog)}", *plog[-12:], sep="\n    ", flush=True)
    sh("docker", "network", "disconnect", "-f", NET, PROMN, check=False)
    sh("docker", "rm", "-f", "-v", PROMN, EXPN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)


def main():
    cleanup()
    os.makedirs(CONF, exist_ok=True)
    sh("docker", "network", "create", NET)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false",
           # spike only: lets the 14-day backfill in (default 5 hours)
           "ZO_INGEST_ALLOWED_UPTO": "400"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080", *LOWDISK, "--tmpfs", "/data"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "prometheus"})
    _, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next(t["token"] for t in json.loads(b)["data"] if t["name"] == "prometheus")
    print("ingestion token prefix:", token[:5], flush=True)
    with open(f"{CONF}/o2token", "w") as f:
        f.write(token)
    with open(f"{CONF}/prometheus.yml", "w") as f:
        f.write(f"""global:
  scrape_interval: 30s
storage:
  tsdb:
    out_of_order_time_window: 15d
scrape_configs:
  - job_name: spk
    static_configs: [{{targets: ["{EXPN}:8000"]}}]
remote_write:
  - url: http://{O2N}:5080/api/default/prometheus/api/v1/write
    metadata_config:
      send: false
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/o2token
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "{KEEP}"
        action: keep
      - source_labels: [__name__, le]
        regex: "{HQ};({DROPPED_LE.replace('.', '[.]')})"
        action: drop
""")
    sh("docker", "run", "-d", "--name", EXPN, "--network", NET, *LOWDISK, "-v", f"{HERE}/exporter.py:/exporter.py:ro",
       "python:3.12-alpine", "python", "-u", "/exporter.py")
    sh("docker", "run", "-d", "--name", PROMN, "--network", NET, "-p", f"{PROM_PORT}:9090", *LOWDISK,
       "--tmpfs", "/prometheus:uid=65534,gid=65534",
       "-v", f"{CONF}:/etc/prometheus:ro", "docker.io/prom/prometheus:v3.2.1",
       "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus",
       "--web.enable-remote-write-receiver")
    wait_http(f"{PBASE}/-/ready", "prometheus", PROMN)
    t0 = time.time()

    payload = write_request(backfill_series(t0))
    print("backfill -> prometheus:", push(f"{PBASE}/api/v1/write", payload), flush=True)
    print("backfill -> openobserve:",
          push(f"{BASE}/api/default/prometheus/api/v1/write", payload, ("prometheus", token)), flush=True)

    while time.time() - t0 < INGEST_S:
        time.sleep(30)
        print(f"ingesting {int(time.time() - t0)}s", flush=True)
    time.sleep(45)
    T = int(time.time() - 30) // 60 * 60
    print(f"query time T={T}, ingest ran {T - int(t0)}s", flush=True)

    # sanity: lowercased streams, keep rule, le drop rule, mixed-case query
    s, b = call(BASE, "GET", "/api/default/streams?type=metrics", ROOT)
    names = sorted(x["name"] for x in json.loads(b).get("list", []) if x["name"].startswith("spk"))
    print("openobserve spk* metric streams:", names)
    les, _ = query(BASE, "/api/default/prometheus/api/v1/query",
                   {"query": f"count by (le) ({HQ.lower()})", "time": T}, ROOT)
    print("openobserve le values kept:", sorted(dict(k)["le"] for k in (les or {})))
    mixed, err = query(BASE, "/api/default/prometheus/api/v1/query", {"query": "Spk_Queue_Depth", "time": T}, ROOT)
    print("openobserve query with mixed-case name Spk_Queue_Depth:",
          f"{len(mixed)} series" if mixed is not None else err)
    full, _ = query(PBASE, "/api/v1/query", {"query": f"histogram_quantile(0.95, sum by (le, provider) "
                                                      f"(rate({HQ}[5m])))", "time": T})
    print("prometheus p95 with all buckets (for reference):", fmt_inst(full))
    sane = ("spk_decoy_total" not in names and "spk_queue_depth" in names
            and "spk_upstream_latency_seconds_bucket" in names
            and les is not None and not ({"0.05", "0.25", "2.5"} & {dict(k)["le"] for k in les}))
    print("sanity (lowercase streams, keep and le drop applied):", sane, flush=True)

    diagnostics(T)
    rows, bad = [], 0
    for name, pe, oe in EXPRS:
        oe = oe or lower(pe)
        pi, pie = query(PBASE, "/api/v1/query", {"query": pe, "time": T})
        oi, oie = query(BASE, "/api/default/prometheus/api/v1/query", {"query": oe, "time": T}, ROOT)
        rp = {"start": T - 900, "end": T, "step": 60}
        pr, pre = query(PBASE, "/api/v1/query_range", {"query": pe, **rp})
        orr, ore = query(BASE, "/api/default/prometheus/api/v1/query_range", {"query": oe, **rp}, ROOT)
        iok, idiff, inote = compare(pi, oi)
        rok, rdiff, rnote = compare(pr, orr)
        empty = not pi
        ok = iok and rok and not empty
        bad += not ok
        rows.append((name, ok, iok, idiff, rok, rdiff))
        print(f"\n[{'MATCH' if ok else 'DIFF'}] {name}\n  prom: {pe}\n  o2:   {oe}\n"
              f"  instant prom: {fmt_inst(pi) if pi is not None else pie}\n"
              f"  instant o2:   {fmt_inst(oi) if oi is not None else oie}\n"
              f"  instant match={iok} maxrel={idiff} {inote}\n"
              f"  range   match={rok} maxrel={rdiff} {rnote or ''} {pre} {ore}"
              f"  points prom={sum(len(v) for v in (pr or {}).values())} "
              f"o2={sum(len(v) for v in (orr or {}).values())}"
              + ("\n  (prometheus returned empty: construct not exercised)" if empty else ""), flush=True)

    print("\nsummary")
    for name, ok, iok, idiff, rok, rdiff in rows:
        print(f"  {'MATCH' if ok else 'DIFF ':5}  instant {iok!s:5} ({idiff})  range {rok!s:5} ({rdiff})  {name}")
    print(f"{len(rows) - bad}/{len(rows)} match, sanity={sane}")
    return 0 if bad == 0 and sane else 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)
