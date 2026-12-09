"""openobserve-logs R3, local docker only, invented data.

Five senders at once re-ship 12 hours of old-timestamp journal lines
(480k each, 2.4M total, oldest first, ~1 MiB batches, one request in flight
per sender, 5xx/429 retried with backoff as Alloy would) into the `journal`
stream of OpenObserve Enterprise v1.2.0 under a 1024m limit. Reports peak
memory, whether lines older than ZO_INGEST_ALLOWED_UPTO are refused, and how:
per record in a 200 or as a whole-batch 4xx. Exit 0 iff no OOM kill or
restart and OpenObserve is healthy afterwards.
"""

import json
import multiprocessing as mp
import os
import random
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, call, sh  # noqa: E402
from loadgen import cleanup, journal_rec, mem, post, start_o2  # noqa: E402

PREFIX, PORT, FGA_PORT = "spklr3", 15464, 18464
SENDERS, PER_SENDER, HOURS, BATCH = 5, 480_000, 12, 4000


def sender(idx, base, token, q):
    rng = random.Random(100 + idx)
    now_us = int(time.time() * 1e6)
    span = HOURS * 3600 * 10**6
    res = {"sent": 0, "ok": 0, "failed": 0, "codes": {}, "errors": {}, "retries": 0, "batches": 0,
           "first_ok_age_h": None, "bytes": 0}
    for off in range(0, PER_SENDER, BATCH):
        n = min(BATCH, PER_SENDER - off)
        recs = [journal_rec(rng, now_us - span + int((off + i) * span / PER_SENDER)) for i in range(n)]
        for attempt in range(10):
            s, b, nbytes = post(base, "/api/default/journal/_json", token, recs, timeout=120)
            res["codes"][str(s)] = res["codes"].get(str(s), 0) + 1
            if s in (200,) or (s is not None and 400 <= s < 500 and s != 429):
                break
            res["errors"].setdefault(f"{s} {b[:200]}", 0)
            res["errors"][f"{s} {b[:200]}"] += 1
            res["retries"] += 1
            time.sleep(min(30, 0.5 * 2 ** attempt))
        res["batches"] += 1
        res["sent"] += n
        if s is None:
            res["errors"]["gave up: OpenObserve unreachable"] = 1
            break
        res["bytes"] += nbytes
        try:
            st = json.loads(b)["status"][0]
            res["ok"] += st.get("successful", 0)
            res["failed"] += st.get("failed", 0)
            if st.get("error"):
                key = f"{s} {st['error'][:160]}"
                res["errors"][key] = res["errors"].get(key, 0) + 1
            if st.get("successful") and res["first_ok_age_h"] is None:
                res["first_ok_age_h"] = (now_us - recs[0]["_timestamp"]) / 3.6e9
        except Exception:
            key = f"{s} {b[:200]}"
            res["errors"][key] = res["errors"].get(key, 0) + 1
    q.put(res)


def main():
    base, o2, token = start_o2(PREFIX, PORT, FGA_PORT)
    idle = mem(o2)
    print("idle:", idle, flush=True)
    samples, stop = [], threading.Event()

    def watch():
        while not stop.is_set():
            m = mem(o2)
            m["t"] = round(time.time() - t0, 1)
            samples.append(m)
            time.sleep(2)

    q = mp.Queue()
    t0 = time.time()
    threading.Thread(target=watch, daemon=True).start()
    procs = [mp.Process(target=sender, args=(i, base, token, q)) for i in range(SENDERS)]
    for p in procs:
        p.start()
    results = [q.get() for _ in procs]
    for p in procs:
        p.join()
    burst_s = time.time() - t0
    time.sleep(30)
    stop.set()
    time.sleep(3)
    final = mem(o2)
    restarts = sh("docker", "inspect", "-f", "{{.RestartCount}}", o2, check=False).strip()
    try:
        with urllib.request.urlopen(f"{base}/healthz", timeout=5) as r:
            health = r.status
    except Exception as e:
        health = repr(e)

    tot = {k: sum(r[k] for r in results) for k in ("sent", "ok", "failed", "retries", "batches", "bytes")}
    codes, errors = {}, {}
    for r in results:
        for k, v in r["codes"].items():
            codes[k] = codes.get(k, 0) + v
        for k, v in r["errors"].items():
            errors[k] = errors.get(k, 0) + v
    print(f"burst: {tot['sent']} lines, {tot['bytes'] / 1e6:.0f} MB JSON in {burst_s:.0f}s "
          f"({tot['sent'] / burst_s:.0f} lines/s); {tot}", flush=True)
    print("HTTP codes per request:", codes, flush=True)
    print("errors (count):", json.dumps(errors, indent=1), flush=True)
    print("age of oldest line in each sender's first accepted batch (h):",
          [round(r["first_ok_age_h"] or -1, 2) for r in results], flush=True)
    end = int(time.time() * 1e6)
    s, b = call(base, "POST", "/api/default/_search", ROOT, {"query": {
        "sql": 'SELECT count(*) AS c, min(_timestamp) AS oldest FROM "journal"',
        "start_time": end - (HOURS + 1) * 3600 * 10**6, "end_time": end, "from": 0, "size": 10}})
    print("search count:", s, b[:300], flush=True)
    try:
        hit = json.loads(b)["hits"][0]
        print(f"=> stored {hit['c']} lines, oldest {(end - hit['oldest']) / 3.6e9:.2f} h old", flush=True)
    except Exception:
        pass
    st = [x["stats_mib"] for x in samples if x.get("stats_mib")]
    rss = [x.get("VmRSS", 0) for x in samples]
    hwm = max([x.get("VmHWM", 0) for x in samples + [final]])
    print(f"memory over {len(samples)} samples: docker stats max {max(st):.0f} MiB, VmRSS max {max(rss):.0f}"
          f" MiB, VmHWM (peak RSS) {hwm:.0f} MiB; after 30s quiet: {final}", flush=True)
    print("timeline (t, stats, rss):", [(x["t"], round(x.get("stats_mib", 0)), round(x.get("VmRSS", 0)))
                                        for x in samples][::3], flush=True)
    oom = final["running"] != "true" or final["oomkilled"] != "false" or restarts != "0" or health != 200
    print(f"running {final['running']} oomkilled {final['oomkilled']} restarts {restarts} healthz {health}")
    print("R3 holds: OOM or not healthy" if oom else "R3 OOM part does not hold: no OOM", flush=True)
    cleanup(PREFIX)
    sys.exit(1 if oom else 0)


if __name__ == "__main__":
    main()
