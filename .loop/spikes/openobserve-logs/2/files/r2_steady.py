"""openobserve-logs R2, local docker only, invented data.

At ~1 GB/day of raw log lines (53 lines/s, ~220-byte messages) into the
`nomad` and `journal` streams through /api/default/<stream>/_json with an
org ingestion token, plus a small OTLP trace and metric load, for 15 minutes
in real time: does OpenObserve Enterprise v1.2.0 under a 1024m limit stay
under 800 MiB? Also reports disk per GB ingested. Exit 0 iff the peak
docker-stats usage stays under 800 MiB with no OOM.
"""

import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, call  # noqa: E402
from loadgen import cleanup, du_mib, journal_rec, mem, nomad_rec, post, start_o2  # noqa: E402

PREFIX, PORT, FGA_PORT = "spklr2", 15462, 18462
DURATION = 15 * 60
RATE = 53
NOMAD_SHARE = 0.6


def otlp_traces(rng, now_ns):
    spans = []
    for _ in range(5):
        st = now_ns - rng.randint(1, 10**9)
        spans.append({"traceId": "%032x" % rng.getrandbits(128), "spanId": "%016x" % rng.getrandbits(64),
                      "name": rng.choice(["GET /search", "POST /ingest", "db.query"]), "kind": 2,
                      "startTimeUnixNano": str(st), "endTimeUnixNano": str(st + rng.randint(10**5, 10**8)),
                      "attributes": [{"key": "http.status_code", "value": {"intValue": "200"}}]})
    return {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "demo-svc"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": spans}]}]}


def otlp_metrics(rng, now_ns):
    pts = [{"asDouble": rng.random() * 100, "timeUnixNano": str(now_ns),
            "attributes": [{"key": "instance", "value": {"stringValue": f"n{i}"}}]} for i in range(100)]
    return {"resourceMetrics": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "demo-svc"}}]},
        "scopeMetrics": [{"scope": {"name": "spike"}, "metrics": [
            {"name": "demo_gauge", "gauge": {"dataPoints": pts}}]}]}]}


def main():
    rng = random.Random(7)
    base, o2, token = start_o2(PREFIX, PORT, FGA_PORT)
    print("idle:", mem(o2), flush=True)
    samples, stats = [], {"lines": 0, "msg_bytes": 0, "json_bytes": 0, "bad": 0, "codes": {}}
    first_body = {}
    start = time.time()
    tick = 0
    while time.time() - start < DURATION:
        t0 = time.time()
        now_us = int(t0 * 1e6)
        n_nomad = sum(rng.random() < NOMAD_SHARE for _ in range(RATE))
        for stream, n, f in (("nomad", n_nomad, nomad_rec), ("journal", RATE - n_nomad, journal_rec)):
            recs = [f(rng, now_us - rng.randint(0, 999_999)) for _ in range(n)]
            s, b, nbytes = post(base, f"/api/default/{stream}/_json", token, recs)
            stats["codes"][str(s)] = stats["codes"].get(str(s), 0) + 1
            first_body.setdefault(stream, f"{s} {b[:300]}")
            stats["lines"] += n
            stats["msg_bytes"] += sum(len(r["message"]) for r in recs)
            stats["json_bytes"] += nbytes
            if s != 200 or '"failed":0' not in b.replace(" ", ""):
                stats["bad"] += 1
        now_ns = int(t0 * 1e9)
        post(base, "/api/default/v1/traces", token, otlp_traces(rng, now_ns))
        if tick % 15 == 0:
            post(base, "/api/default/v1/metrics", token, otlp_metrics(rng, now_ns))
        if tick % 10 == 0:
            m = mem(o2)
            m["t"] = int(t0 - start)
            samples.append(m)
            if tick % 60 == 0:
                print("mem:", m, flush=True)
        tick += 1
        time.sleep(max(0, 1 - (time.time() - t0)))
    elapsed = time.time() - start
    print("first responses:", first_body, flush=True)
    print(f"sent over {elapsed:.0f}s:", stats, f"= {stats['lines'] / elapsed:.1f} lines/s,",
          f"{stats['msg_bytes'] / elapsed * 86400 / 1e9:.2f} GB/day of messages,",
          f"{stats['json_bytes'] / elapsed * 86400 / 1e9:.2f} GB/day of JSON", flush=True)

    # Wait for the WAL to be written out as parquet (ZO_MAX_FILE_RETENTION_TIME, 600s by default).
    flushed = None
    for i in range(80):
        s, b = call(base, "GET", "/api/default/streams?type=logs", ROOT)
        st = {x["name"]: x.get("stats", {}) for x in json.loads(b).get("list", [])} if s == 200 else {}
        if i % 6 == 0:
            print("stream stats:", json.dumps(st)[:600], "| wal", du_mib(o2, "/data/wal"),
                  "MiB, stream dir", du_mib(o2, "/data/stream"), "MiB", "| mem", mem(o2), flush=True)
        docs = sum(v.get("doc_num", 0) for k, v in st.items() if k in ("nomad", "journal"))
        if docs >= stats["lines"] * 0.99:
            flushed = st
            break
        time.sleep(10)
    final = mem(o2)
    print("final mem:", final, flush=True)
    print("stream stats when flushed:", json.dumps(flushed), flush=True)
    stream_mib = du_mib(o2, "/data/stream")
    wal_mib = du_mib(o2, "/data/wal")
    gb_msgs = stats["msg_bytes"] / 1e9
    print(f"disk: /data/stream {stream_mib} MiB, /data/wal {wal_mib} MiB for {gb_msgs * 1000:.1f} MB of messages"
          f" ({stats['json_bytes'] / 1e6:.1f} MB JSON incl. labels)", flush=True)
    if stream_mib:
        print(f"=> {stream_mib / 1024 / gb_msgs:.3f} GiB on disk per GB of messages "
              f"(stream dir, includes traces/metrics)", flush=True)
    steady = [x["stats_mib"] for x in samples if x.get("stats_mib") and x["t"] >= 300]
    allm = [x["stats_mib"] for x in samples if x.get("stats_mib")]
    rss = [x.get("VmRSS", 0) for x in samples]
    hwm = max([x.get("VmHWM", 0) for x in samples + [final]])
    oom = final["oomkilled"] != "false" or final["running"] != "true"
    print(f"docker stats MiB: min {min(allm):.0f} max {max(allm):.0f}; steady (t>=300s) "
          f"median {sorted(steady)[len(steady) // 2]:.0f} max {max(steady):.0f}; VmRSS max {max(rss):.0f};"
          f" VmHWM (peak RSS) {hwm:.0f}; running/oomkilled {final['running']}/{final['oomkilled']};"
          f" failed batches {stats['bad']}")
    ok = max(allm) < 800 and hwm < 800 and not oom and stats["bad"] == 0
    print("R2 holds (over 800 MiB, OOM or failed ingest)" if not ok else "R2 does not hold: under 800 MiB")
    cleanup(PREFIX)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
