"""R3 spike for openobserve-databases-view: does a psycopg CLIENT span per
OpenViking statement, the db_monitoring rollup and the Databases pages push
OpenObserve Enterprise v1.2.0 past 1536 MiB?

Live numbers (taken before this run, read-only): the openviking database showed
12,820 transactions on the last day, 14,668/day over 7 days, a peak hour of
1.19/s and a peak 5 min of 2.03/s. This run sends psycopg-shaped CLIENT spans
(the attribute set spike:openobserve-databases-view/1 saw) at 2x the peak 5 min,
4.1/s, on top of a background of other spans at production's busiest hour
(8,135/h, 2.3/s).

Phases, on one OpenObserve under --memory 1536m with the production env minus
S3/OpenFGA (as spike 1):
  idle 60 s, background only 300 s, a 4.5 h backfill of both at the same rates
  (inside the default 5 h ingest window), then live at both rates while two
  tabs read /db_monitoring/databases and /queries over 24 h every 30 s, until
  two rollup ticks after the live start have written _o2_db_stats rows.
Invented names only. Exit 0 iff no OOM kill, no restart, every page read 200
and peak anon under 1300 MiB (85% of 1536).
"""

import base64
import json
import os
import random
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

O2_IMG = ("public.ecr.aws/zinclabs/openobserve-enterprise@sha256:"
          "fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc")
O2, SIDE, PORT = "spkdbl-o2", "spkdbl-side", 15640
USER, PW = "root@example.com", "Complexpass#123"
BASE = f"http://127.0.0.1:{PORT}"
AUTH = "Basic " + base64.b64encode(f"{USER}:{PW}".encode()).decode()
MEM_MIB, LIMIT_MIB = 1536, 1300
DB_RATE, BG_RATE = 4.1, 2.3
BACKFILL_S = int(4.5 * 3600)
DB, HOST = "quornelt", "spkdbl-pg"
random.seed(7)

TABLES = ["zarqon.plimvet", "zarqon.trevask", "zarqon.mulbord", "zarqon.feskarn", "zarqon.dovlint"]
TEMPLATES = []
for t in TABLES:
    TEMPLATES += [
        f"SELECT id, nolb, vrask FROM {t} WHERE id = %s",
        f"SELECT count(*) FROM {t} WHERE grenth = %s",
        f"SELECT id, nolb FROM {t} WHERE grenth = %s ORDER BY plorv <=> %s LIMIT %s",
        f"INSERT INTO {t} (id, nolb, vrask) VALUES (%s, %s, %s) ON CONFLICT (id) DO UPDATE SET nolb = EXCLUDED.nolb",
        f"UPDATE {t} SET vrask = %s WHERE id = %s",
        f"DELETE FROM {t} WHERE id = %s",
        f"SELECT column_name FROM information_schema.columns WHERE table_name = %s",
    ]
WEIGHTS = [1.0 / (i + 1) for i in range(len(TEMPLATES))]
BG_OPS = ["ov_postgres.load_collection", "ov_postgres.aggregate_data", "embark.pull", "bifrost.chat", "ov.search"]


def statement():
    if random.random() < 0.05:  # variable IN-list length: fingerprint cardinality
        n = random.randint(1, 60)
        return f"SELECT id FROM zarqon.plimvet WHERE id IN ({', '.join(['%s'] * n)})"
    return random.choices(TEMPLATES, WEIGHTS)[0]


def sh(*args, check=True):
    return subprocess.run(list(args), capture_output=True, text=True, check=check).stdout.strip()


def call(method, path, body=None, timeout=120, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, method=method, data=data)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
    except Exception as e:  # connection reset during an OOM restart
        return 0, repr(e)[:200]


def attr(k, v):
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    return {"key": k, "value": {"stringValue": v}}


def hexid(n):
    return "%0*x" % (n * 2, random.getrandbits(n * 8))


def build(ts_ns_list_db, ts_ns_list_bg):
    """One OTLP JSON body: background spans, each the parent of the db spans near it."""
    ov, other = [], []
    parents = []
    for ts in ts_ns_list_bg:
        tid, sid = hexid(16), hexid(8)
        op = random.choice(BG_OPS)
        svc = "openviking" if op.startswith("ov") else op.split(".")[0]
        span = {"traceId": tid, "spanId": sid, "name": op, "kind": 1,
                "startTimeUnixNano": str(ts), "endTimeUnixNano": str(ts + random.randint(2, 80) * 10**6),
                "attributes": [attr("spike.k", "blorv")], "status": {}}
        (ov if svc == "openviking" else other).append((svc, span))
        if svc == "openviking":
            parents.append((tid, sid))
    for ts in ts_ns_list_db:
        tid, psid = random.choice(parents) if parents else (hexid(16), "")
        st = statement()
        span = {"traceId": tid, "spanId": hexid(8), "name": st.split()[0], "kind": 3,
                "startTimeUnixNano": str(ts), "endTimeUnixNano": str(ts + int(random.lognormvariate(13, 1.2))),
                "attributes": [attr("db.system", "postgresql"), attr("db.name", DB), attr("db.user", "spk"),
                               attr("db.statement", st), attr("net.peer.name", HOST),
                               attr("net.peer.port", 5432)],
                "status": {"code": 2} if random.random() < 0.002 else {}}
        if psid:
            span["parentSpanId"] = psid
        ov.append(("openviking", span))
    by_svc = {}
    for svc, span in ov + other:
        by_svc.setdefault(svc, []).append(span)
    return {"resourceSpans": [{"resource": {"attributes": [attr("service.name", s)]},
                               "scopeSpans": [{"scope": {"name": "spike"}, "spans": sp}]}
                              for s, sp in by_svc.items()]}


def send(db_ts, bg_ts):
    st, b = call("POST", "/api/default/v1/traces", raw=json.dumps(build(db_ts, bg_ts)).encode())
    return st, b


def poisson_ts(rate, t0, t1):
    out, t = [], t0
    while True:
        t += random.expovariate(rate)
        if t >= t1:
            return out
        out.append(int(t * 1e9))


class Sampler:
    def __init__(self, cid):
        loop = (f"D=/sys/fs/cgroup/docker/{cid}; while true; do "
                "echo S $(cat $D/memory.current 2>/dev/null || echo 0) "
                "$(grep '^anon ' $D/memory.stat 2>/dev/null | cut -d' ' -f2) "
                "$(grep '^oom_kill ' $D/memory.events 2>/dev/null | cut -d' ' -f2); sleep 0.2; done")
        self.p = subprocess.Popen(["docker", "exec", SIDE, "sh", "-c", loop], stdout=subprocess.PIPE, text=True)
        self.lock = threading.Lock()
        self.samples = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            p = line.split()
            if len(p) != 4 or p[0] != "S":
                continue
            try:
                s = {"t": time.time(), "cur": int(p[1]) / 1048576, "anon": int(p[2]) / 1048576, "oom": int(p[3])}
            except ValueError:
                continue
            with self.lock:
                self.samples.append(s)

    def window(self, t0, t1):
        with self.lock:
            w = [s for s in self.samples if t0 <= s["t"] <= t1]
        if not w:
            return {"n": 0, "anon_max": 0, "anon_min": 0, "anon_end": 0, "cur_max": 0, "oom": -1}
        return {"n": len(w), "anon_max": max(s["anon"] for s in w), "anon_min": min(s["anon"] for s in w),
                "anon_end": w[-1]["anon"], "cur_max": max(s["cur"] for s in w), "oom": max(s["oom"] for s in w)}


def fmt(w):
    return (f"anon max {w['anon_max']:.0f} MiB (min {w['anon_min']:.0f}, end {w['anon_end']:.0f}), "
            f"memory.current max {w['cur_max']:.0f}, oom_kill {w['oom']}, samples {w['n']}")


def inspect():
    s = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}} {{.RestartCount}}", O2,
           check=False).split()
    return {"running": s[0], "oomkilled": s[1], "restarts": int(s[2])} if len(s) == 3 else {}


def cleanup():
    for c in (O2, SIDE):
        sh("docker", "rm", "-f", c, check=False)


def start():
    cleanup()
    sh("docker", "run", "-d", "--name", SIDE, "--privileged", "--cgroupns=host", "--pid=host",
       "alpine:latest", "sleep", "infinity")
    env = {"ZO_LOCAL_MODE": "true", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
           "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_TELEMETRY": "false", "ZO_MMDB_DISABLE_DOWNLOAD": "true",
           "ZO_ROOT_USER_EMAIL": USER, "ZO_ROOT_USER_PASSWORD": PW}
    args = ["docker", "run", "-d", "--name", O2, "--memory", f"{MEM_MIB}m", "--memory-swap", f"{MEM_MIB}m",
            "--cpus", "4", "--restart", "unless-stopped", "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_IMG)
    for _ in range(120):
        try:
            if urllib.request.urlopen(BASE + "/healthz", timeout=2).status == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    return sh("docker", "inspect", "-f", "{{.Id}}", O2)


def live_sender(stop, rates, counts):
    db_rate, bg_rate = rates
    while not stop.is_set():
        t0 = time.time()
        db = poisson_ts(db_rate, t0 - 1, t0) if db_rate else []
        bg = poisson_ts(bg_rate, t0 - 1, t0)
        st, _ = send(db, bg)
        counts["db"] += len(db)
        counts["bg"] += len(bg)
        counts["bad"] += st != 200
        time.sleep(max(0.0, 1 - (time.time() - t0)))


def backfill(sm):
    now = time.time()
    t, sent, bad, chunk = now - BACKFILL_S, 0, 0, 300
    while t < now - 60:
        t1 = min(t + chunk, now - 60)
        db, bg = poisson_ts(DB_RATE, t, t1), poisson_ts(BG_RATE, t, t1)
        st, b = send(db, bg)
        sent += len(db) + len(bg)
        bad += st != 200
        if st != 200 and bad < 3:
            print("backfill non-200:", st, b[:200], flush=True)
        t = t1
    return sent, bad


def read_pages(tab):
    now = int(time.time() * 1e6)
    q = {"start_time": now - 24 * 3600 * 10**6, "end_time": now}
    out = []
    for ep, extra in (("databases", {}), ("queries", {"system": "postgresql"})):
        t0 = time.time()
        st, b = call("GET", f"/api/default/db_monitoring/{ep}?" + urllib.parse.urlencode({**q, **extra}))
        rows, fresh = -1, {}
        try:
            j = json.loads(b)
            rows, fresh = len(j.get("hits", [])), j.get("freshness", {})
        except ValueError:
            pass
        out.append({"tab": tab, "ep": ep, "status": st, "secs": time.time() - t0, "rows": rows,
                    "data_through": fresh.get("data_through"), "tail_truncated": fresh.get("tail_truncated")})
    return out


def stats_windows():
    now = int(time.time() * 1e6)
    st, b = call("POST", "/api/default/_search?type=logs",
                 {"query": {"sql": 'SELECT window_start, count(*) AS n FROM "_o2_db_stats" GROUP BY window_start '
                                   'ORDER BY window_start', "start_time": now - 26 * 3600 * 10**6,
                            "end_time": now + 60 * 10**6, "from": 0, "size": 500}})
    try:
        return [(h["window_start"], h["n"]) for h in json.loads(b).get("hits", [])]
    except (ValueError, KeyError, AttributeError):
        return []


def main():
    try:
        cid = start()
        sm = Sampler(cid)
        time.sleep(60)
        t_idle = time.time()
        time.sleep(60)
        idle = sm.window(t_idle, time.time())
        print("idle 60 s:", fmt(idle), flush=True)

        counts = {"db": 0, "bg": 0, "bad": 0}
        stop = threading.Event()
        t_bg = time.time()
        th = threading.Thread(target=live_sender, args=(stop, (0, BG_RATE), counts), daemon=True)
        th.start()
        time.sleep(300)
        stop.set()
        th.join()
        bgw = sm.window(t_bg, time.time())
        print(f"background only 300 s ({counts['bg']} spans, {counts['bad']} non-200):", fmt(bgw), flush=True)

        t_bf = time.time()
        sent, bad = backfill(sm)
        bfw = sm.window(t_bf, time.time())
        print(f"backfill {BACKFILL_S} s of spans: {sent} spans in {time.time() - t_bf:.0f} s, {bad} non-200;",
              fmt(bfw), flush=True)

        counts = {"db": 0, "bg": 0, "bad": 0}
        stop = threading.Event()
        t_live = time.time()
        th = threading.Thread(target=live_sender, args=(stop, (DB_RATE, BG_RATE), counts), daemon=True)
        th.start()
        reads, windows_before = [], {w for w, _ in stats_windows()}
        print("rollup windows before live:", len(windows_before), flush=True)
        new_windows, deadline = [], t_live + 50 * 60
        while time.time() < deadline:
            with ThreadPoolExecutor(2) as ex:
                for r in ex.map(read_pages, ("A", "B")):
                    reads += r
            time.sleep(30)
            wins = stats_windows()
            new_windows = [(w, n) for w, n in wins if w not in windows_before]
            if len(new_windows) >= 2 and time.time() - t_live > 120:
                # read once more after the second rollup landed
                with ThreadPoolExecutor(2) as ex:
                    for r in ex.map(read_pages, ("A", "B")):
                        reads += r
                break
        stop.set()
        th.join()
        livew = sm.window(t_live, time.time())
        print(f"live {time.time() - t_live:.0f} s with reads ({counts['db']} db spans, {counts['bg']} bg spans, "
              f"{counts['bad']} non-200):", fmt(livew), flush=True)
        wins = stats_windows()
        print(f"_o2_db_stats windows: {len(wins)} total, rows {sum(n for _, n in wins)}; "
              f"new since live start: {new_windows}", flush=True)
        for ep in ("databases", "queries"):
            r = [x for x in reads if x["ep"] == ep]
            print(f"{ep}: {len(r)} reads, statuses {sorted({x['status'] for x in r})}, "
                  f"max {max(x['secs'] for x in r):.2f} s, rows last {r[-1]['rows']}, "
                  f"data_through last {r[-1]['data_through']}, tail_truncated seen "
                  f"{sorted({str(x['tail_truncated']) for x in r})}", flush=True)
        for x in reads[-4:]:
            print("last read:", x)
        allw = sm.window(t_idle, time.time())
        ins = inspect()
        print("whole run:", fmt(allw), "| docker:", ins)
        logs = sh("docker", "logs", "--tail", "4000", O2, check=False)
        errs = [ln for ln in logs.splitlines() if "db_monitoring" in ln and ("ERROR" in ln or "WARN" in ln)]
        print("db_monitoring warn/error lines:", len(errs), [e[:250] for e in errs[-5:]])
        ok_http = all(x["status"] == 200 for x in reads)
        passed = (ok_http and ins.get("restarts", 1) == 0 and ins.get("oomkilled") == "false"
                  and allw["oom"] == 0 and allw["anon_max"] < LIMIT_MIB and len(new_windows) >= 2)
        print(f"\nRESULT idle_anon={idle['anon_max']:.0f} bg_peak={bgw['anon_max']:.0f} "
              f"backfill_peak={bfw['anon_max']:.0f} live_peak={livew['anon_max']:.0f} "
              f"pages_ok={ok_http} rollups={len(new_windows)} passed={passed}")
        return 0 if passed else 1
    finally:
        if not os.environ.get("KEEP"):
            cleanup()


if __name__ == "__main__":
    sys.exit(main())
