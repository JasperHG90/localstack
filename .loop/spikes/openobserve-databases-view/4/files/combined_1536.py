"""openobserve-databases-view R3: Databases spans and log dashboards together at 1536 MiB.

Reuses the load of spike:openobserve-logs/8-9 (r6_1536.py: 4.6M invented log lines loaded under 3g,
WAL flushed, then a fresh production-env container under --memory=1536m --memory-swap=1536m,
8 CPUs, 60 lines/s trickle) and of spike:openobserve-databases-view/2 (dbload_spike.py: a 4.5 h
backfill of background spans at 2.3/s and psycopg CLIENT spans at 4.1/s, then both live, and two
tabs reading /db_monitoring/databases and /queries over 24 h every 30 s). Both modules are imported
from the repo copies, unchanged; only names, port and the order of steps are set here.

In the 1536m container: idle 60 s (trickle only), trace backfill, then live spans and Databases
reads start. After the first new _o2_db_stats rollup window lands: three 24 h opens of the 13
Services + Cluster Overview log panels, then two tabs at once (26 queries), 30 s apart. After the
second new rollup window: two tabs once more. Exit 0 iff every log and Databases query is 200, no
OOM kill, no restart, two rollups landed, and peak sampled anon over the whole 1536m phase < 1380.
"""

import importlib.util
import threading
import time
from concurrent.futures import ThreadPoolExecutor

REPO = "/home/vscode/workspace/.loop/spikes"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


r6 = load("r6", f"{REPO}/openobserve-logs/8/files/r6_1536.py")
db = load("db", f"{REPO}/openobserve-databases-view/2/files/dbload_spike.py")

r6.O2, r6.SIDE, r6.VOL, r6.PORT = "spkcmb-o2", "spkcmb-side", "spkcmb-data", 15660
db.O2, db.SIDE, db.PORT = r6.O2, r6.SIDE, r6.PORT
db.BASE = f"http://127.0.0.1:{r6.PORT}"
r6.BASE_ENV["ZO_MMDB_DISABLE_DOWNLOAD"] = "true"
LIMIT = r6.LIMIT_MIB


def last10(sm):
    w = sm.window(time.time() - 10, time.time())
    return w.get("anon_max", 0), w.get("cur_max", 0)


def main():
    for c in (r6.O2, r6.SIDE):
        r6.sh("docker", "rm", "-f", c, check=False)
    r6.sh("docker", "volume", "rm", r6.VOL, check=False)
    r6.sh("docker", "run", "-d", "--name", r6.SIDE, "--privileged", "--cgroupns=host", "--pid=host",
          "alpine:3.20", "sleep", "infinity")
    stop_logs, stop_spans, stop_reads = threading.Event(), threading.Event(), threading.Event()
    try:
        sm = r6.run_o2("3g", {"ZO_MAX_FILE_RETENTION_TIME": "60"})
        r6.ingest(sm)
        t_wait = time.time()
        while time.time() - t_wait < 900:
            wal = sm.wal_mib()
            if wal is not None and wal < 20:
                break
            time.sleep(15)
        print(f"flushed after {time.time() - t_wait:.0f}s: wal {sm.wal_mib()} MiB", flush=True)
        threading.Thread(target=r6.trickle, args=(stop_logs,), daemon=True).start()

        sm = r6.run_o2("1536m", old=sm)
        t_phase = time.time()
        r6.warm_up()
        time.sleep(30)
        t = time.time()
        time.sleep(60)
        idle = sm.window(t, time.time())
        print(f"\nIDLE 60 s (log trickle only): {r6.fmt(idle)}", flush=True)

        t = time.time()
        sent, bad = db.backfill(sm)
        bfw = sm.window(t, time.time())
        print(f"BACKFILL {db.BACKFILL_S} s of spans: {sent} spans in {time.time() - t:.0f} s, {bad} non-200; "
              f"{r6.fmt(bfw)}", flush=True)
        time.sleep(30)
        print(f"after backfill, last 10 s anon/cur: {last10(sm)}", flush=True)

        counts = {"db": 0, "bg": 0, "bad": 0}
        t_live = time.time()
        threading.Thread(target=db.live_sender, args=(stop_spans, (db.DB_RATE, db.BG_RATE), counts),
                         daemon=True).start()
        reads = []

        def reader():
            while not stop_reads.is_set():
                with ThreadPoolExecutor(2) as ex:
                    for r in ex.map(db.read_pages, ("A", "B")):
                        reads.extend(r)
                stop_reads.wait(30)

        threading.Thread(target=reader, daemon=True).start()
        before = {w for w, _ in db.stats_windows()}
        print(f"LIVE start: rollup windows before live {len(before)}", flush=True)
        rollup_seen = []

        def wait_rollups(n, deadline):
            while time.time() < deadline:
                new = [(w, c) for w, c in db.stats_windows() if w not in before]
                for w, c in new:
                    if w not in [x[0] for x in rollup_seen]:
                        rollup_seen.append((w, c))
                        print(f"  rollup window {w} landed ({c} rows) at live+{time.time() - t_live:.0f}s; "
                              f"last 10 s anon/cur {last10(sm)}", flush=True)
                if len(rollup_seen) >= n:
                    return True
                time.sleep(20)
            return False

        steps = []
        got1 = wait_rollups(1, t_live + 35 * 60)
        print(f"live until rollup 1 ({time.time() - t_live:.0f}s): {r6.fmt(sm.window(t_live, time.time()))}",
              flush=True)
        if got1:
            for i in (1, 2, 3):
                steps.append((f"open #{i} 24h", r6.round_(sm, f"open #{i} 24h", 24)))
                time.sleep(30)
                print(f"  between steps, last 10 s anon/cur: {last10(sm)}", flush=True)
            steps.append(("two tabs 24h", r6.round_(sm, "two tabs 24h", 24, copies=2)))
            time.sleep(30)
            print(f"  between steps, last 10 s anon/cur: {last10(sm)}", flush=True)
        got2 = got1 and wait_rollups(2, t_live + 55 * 60)
        if got2:
            steps.append(("two tabs after rollup 2", r6.round_(sm, "two tabs after rollup 2", 24, copies=2)))
            time.sleep(30)
        stop_reads.set()
        stop_spans.set()
        time.sleep(5)
        livew = sm.window(t_live, time.time())
        phase = sm.window(t_phase, time.time())
        ins = r6.inspect()
        print(f"\nLIVE {time.time() - t_live:.0f}s ({counts['db']} db spans, {counts['bg']} bg spans, "
              f"{counts['bad']} non-200): {r6.fmt(livew)}")
        print(f"WHOLE 1536m phase: {r6.fmt(phase)} | docker {ins}")
        print(f"rollups since live: {rollup_seen}")
        for ep in ("databases", "queries"):
            r = [x for x in reads if x["ep"] == ep]
            print(f"{ep}: {len(r)} reads, statuses {sorted({x['status'] for x in r})}, "
                  f"max {max((x['secs'] for x in r), default=0):.2f}s, rows last {r[-1]['rows'] if r else None}")
        print("\n#### summary: step, pass, anon start, anon peak, memory.current peak, slowest s")
        print(f"   idle              anon {idle.get('anon_max', 0):.0f}  cur {idle.get('cur_max', 0):.0f}")
        print(f"   backfill          peak {bfw.get('anon_max', 0):.0f}  cur {bfw.get('cur_max', 0):.0f}")
        for name, (ok, w, res) in steps:
            print(f"   {name:24} {'PASS' if ok else 'FAIL'}  start {w.get('anon_start', 0):5.0f}  "
                  f"peak {w.get('anon_max', 0):5.0f}  cur {w.get('cur_max', 0):5.0f}  "
                  f"slowest {max(r['secs'] for r in res):6.2f}")
        reads_ok = bool(reads) and all(x["status"] == 200 for x in reads)
        good = (got2 and len(steps) == 5 and all(ok for _, (ok, _, _) in steps) and reads_ok
                and phase.get("anon_max", 1e9) < LIMIT and phase.get("oom_kill_max", 1) == 0
                and ins.get("restarts", 1) == 0 and ins.get("oomkilled") == "false")
        print(f"\nRESULT: {'PASS' if good else 'FAIL'} rollups={len(rollup_seen)} reads_ok={reads_ok} "
              f"phase_peak_anon={phase.get('anon_max', 0):.0f} (limit {LIMIT})")
        return 0 if good else 1
    finally:
        stop_reads.set()
        stop_spans.set()
        stop_logs.set()
        for c in (r6.O2, r6.SIDE):
            r6.sh("docker", "rm", "-f", c, check=False)
        r6.sh("docker", "volume", "rm", r6.VOL, check=False)


if __name__ == "__main__":
    raise SystemExit(main())
