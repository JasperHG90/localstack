"""openobserve-logs R5 (long series): does the 1 h dashboard peak level off under 1536 MiB?

r8: same load and helpers as spike openobserve-logs/9 (r7_1536_series.py), but no 24 h steps.
In a fresh production-env container under --memory=1536m with one day loaded (4.6M invented
lines, WAL flushed) and a 60 lines/s trickle: 60 opens of the 13 Services + Cluster Overview
log panels at 1 h, 60 s apart; then 10 minutes idle; then 10 more opens, 60 s apart.
Exit 0 iff no OOM/restart, every query 200, max anon peak < 1380 MiB, and either
max(peaks 51-60) - max(peaks 31-40) <= 30 MiB, or max(post-idle peaks) <= max(peaks 51-60).

Original r7 header: does OpenObserve Enterprise v1.2.0 hold one day's logs under a hard 1536 MiB limit?

Same load as spike openobserve-log-dashboards/4 and /5 (this file is r5_mitigate.py with a new
main): 4.6M invented lines loaded under 3g, WAL flushed, then a fresh container on the same volume
with the production env under --memory=1536m --memory-swap=1536m and a 60 lines/s trickle. Then:
three 24 h opens in a row of the 13 Services and Cluster Overview log panels, two tabs at once
(26 queries), and one 24 h Logs-page search (SELECT * ... LIMIT 100 and a regexp_like count over
nomad, sent together as search_type=ui). Exit 0 iff every step has all HTTP 200, no OOM kill, no
restart, and peak sampled anon under 1380 MiB (90% of 1536).

r7 adds, in the same container after those steps: the 13 panels at a 1 h range, 15 opens
~90 s apart. Exit 0 also needs every 1 h open to pass and the series to level off: the highest
peak of opens 11-15 no more than 30 MiB above the highest of opens 6-10.

Original header: openobserve-log-dashboards R3 (third run, mitigations). Same load as the second run;
then, for each config in CONFIGS, a fresh 1024m container on the same volume runs the 13 panels
three times in a row (anon does not fall back between rounds, spike 4), then two tabs.
Exit 0 iff at least one config holds all three rounds under 900 MiB anon with no OOM.

openobserve-log-dashboards R3 (second run, steady state), local docker only, invented data.

Spike 3 measured right after a 40,000 lines/s burst with 320 MiB of WAL still
unflushed. This run loads the day under a 3g cap with a 60 s WAL retention,
waits for the WAL to empty, then recreates the container on the same volume
with the production env under 1024m (P-), and again with
ZO_MEMORY_CACHE_ENABLED=false (M-). Exit code covers P- only.
The description below is the original one, for the query rounds.

Does opening the Services and Cluster Overview log panels over 24 h, all at
once, keep OpenObserve Enterprise v1.2.0 inside its 1024 MiB job at one day's
volume (about 4.6M lines, about 1 GB)?

1. OpenObserve runs with --memory=1024m --memory-swap=1024m, 8 CPUs (the
   orangepi4a has 8 cores), --restart unless-stopped (Nomad restarts it), and
   the production env from openobserve.hcl except: local disk instead of S3,
   ZO_TELEMETRY=false, and ZO_INGEST_ALLOWED_UPTO=25 so a day of back-dated
   lines is accepted.
2. 4.6M invented lines (60% nomad, 40% journal, about 220 bytes each, about
   3% error lines) go in through /_json in time order across the last 23 h,
   2000 lines per request, throttled so anon memory stays under ~600 MiB.
3. Wait until the WAL has flushed to parquet, then start a steady 60 lines/s
   trickle (production is ~53/s) that runs until the end.
4. Round A (cold) and round B (warm): the 13 log panel queries of Services
   (10) and Cluster Overview (3), as the plan writes them, all at once over
   24 h. Round C (informational): 26 at once, two tabs.
   If A or B fails, the same 13 run over 6 h and then 1 h.
A sidecar samples the container cgroup every ~0.2 s: anon (memory.stat),
memory.current (includes reclaimable page cache), oom_kill, VmHWM/VmRSS.

Exit 0 iff rounds A and B finish with every query HTTP 200, no OOM kill, no
restart, and peak sampled anon under 900 MiB.
"""

import base64
import os
import http.client
import json
import random
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

IMG = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
P = "spklong"
O2, SIDE, VOL, PORT = f"{P}-o2", f"{P}-side", f"{P}-data", 15656
ROOT = ("root@example.com", "Complexpass#123")
AUTH = "Basic " + base64.b64encode(f"{ROOT[0]}:{ROOT[1]}".encode()).decode()
TOTAL = int(os.environ.get("SPIKE_TOTAL", "4600000"))
NOMAD_SHARE = 0.6
BATCH = 2000
LIMIT_MIB = 1380
RX = r"(?i)\b(error|exception|traceback|panic|fatal)\b"
RX_NARROW = r"(?i)\b(error|exception|panic|fatal)\b"


def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"failed: {' '.join(a)}\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


# ---------------------------------------------------------------- invented data
HOSTS = [("node-a", .55), ("node-b", .30), ("node-c", .10), ("node-d", .045), ("node-e", .005)]
TASKS = ["openobserve", "bifrost-proxy", "bifrost-worker", "hermes", "hermes-gateway", "redis",
         "redis-cache", "vault-agent", "vault", "registry", "registry-gc", "openviking", "ov-dash",
         "embark-api", "embark-ui", "nats", "postgres", "haproxy", "seaweedfs-master",
         "seaweedfs-volume", "seaweedfs-filer", "alloy", "grafana", "loki", "tempo", "prometheus",
         "openfga", "oauth2-proxy", "searxng", "open-webui", "mlflow-ui", "retrieval-eval"]
TASK_W = [1 / (i + 1.5) for i in range(len(TASKS))]
UNITS = ["nomad.service", "consul.service", "docker.service", "vault.service", "containerd.service",
         "systemd-journald.service", "sshd.service", "cron.service", "kernel", "systemd-logind.service",
         "NetworkManager.service", "chrony.service", "seaweedfs.service", "tailscaled.service",
         "systemd-resolved.service", "unattended-upgrades.service", "rsyslog.service", None]
UNIT_W = [1 / (i + 1.2) for i in range(len(UNITS))]
LEVELS = ["info", "info", "info", "notice", "warning", "debug", "err", None]
WORDS = ("request handled upstream latency queue worker session token cache miss hit flush "
         "compaction segment shard replica leader follower heartbeat lease renew rotate "
         "snapshot volume chunk object bucket policy route backend connect accept close "
         "retry timeout status ok user path method bytes duration span trace metric").split()
OK_TPL = ["GET /api/v1/{w} 200 {n}ms", "level=info msg=\"{w} {w} done\" dur={n}ms",
          "{w} {w}: processed {n} items", "INFO [{w}] {w} {w} id={h}", "no errors found in {n} files",
          "terrorist-detection {w} disabled", "msg=exceptional {w} latency={n}ms", "warn: {w} at {n}%",
          "error=nil {w} ok", "{w}_error_count=0 {w}", "debug {w} {w} {w} {h} {h}"]
ERR_TPL = ["ERROR {w} {w} timed out after {n}ms", "Traceback (most recent call last): {w}",
           "panic: runtime error: {w} {w}", "fatal: {w} not found", "java.lang.IllegalStateException {w}",
           "Exception in thread {w} {w}", "level=error msg=\"{w} failed\" err={h}", "FATAL {w} {w}"]


def body(rng, err):
    tpl = rng.choice(ERR_TPL if err else OK_TPL)
    s = tpl.replace("{n}", str(rng.randint(1, 9999)))
    while "{w}" in s:
        s = s.replace("{w}", rng.choice(WORDS), 1)
    while "{h}" in s:
        s = s.replace("{h}", "%08x" % rng.getrandbits(32), 1)
    pad = rng.randint(20, 330)
    extra = []
    while sum(len(x) + 1 for x in extra) < pad:
        extra.append(rng.choice(WORDS) + "=" + ("%x" % rng.getrandbits(rng.choice((8, 16, 24)))))
    return s + " " + " ".join(extra)


def rows(rng, stream, n, t0_us, t1_us):
    hosts = rng.choices([h for h, _ in HOSTS], [w for _, w in HOSTS], k=n)
    out = []
    for i in range(n):
        ts = t0_us + (t1_us - t0_us) * i // n
        err = rng.random() < 0.03
        if stream == "nomad":
            task = rng.choices(TASKS, TASK_W)[0]
            out.append({"_timestamp": ts, "host": hosts[i], "task": task,
                        "alloc_id": "%08x-0000-4000-8000-%012x" % (hash(task + hosts[i]) & 0xffffffff, 7),
                        "stream": "stderr" if rng.random() < .3 else "stdout",
                        "filename": f"/nomad/alloc/x/alloc/logs/{task}.stdout.0", "body": body(rng, err)})
        else:
            unit = rng.choices(UNITS, UNIT_W)[0]
            r = {"_timestamp": ts, "host": hosts[i], "nodename": hosts[i],
                 "job": "loki.source.journal.journal", "body": body(rng, err)}
            if unit:
                r["unit"] = unit
            lv = "err" if err else rng.choice(LEVELS)
            if lv:
                r["level"] = lv
            out.append(r)
    return out


# ---------------------------------------------------------------- docker / http
class Conn:
    def __init__(self, timeout=600):
        self.timeout = timeout
        self.c = None

    def req(self, method, path, body=None):
        for attempt in range(2):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=self.timeout)
                data = json.dumps(body).encode() if body is not None else None
                self.c.request(method, path, body=data,
                               headers={"Authorization": AUTH, "Content-Type": "application/json"})
                r = self.c.getresponse()
                return r.status, r.read().decode(errors="replace")
            except Exception as e:  # connection reset on restart, timeouts
                self.c = None
                if attempt:
                    return None, repr(e)
                time.sleep(1)


def healthy(tries=120):
    for _ in range(tries):
        s, _ = Conn(5).req("GET", "/healthz")
        if s == 200:
            return True
        time.sleep(1)
    return False


def inspect():
    s = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}} {{.RestartCount}}", O2,
           check=False).split()
    return {"running": s[0], "oomkilled": s[1], "restarts": int(s[2])} if len(s) == 3 else {}


class Sampler:
    """Streams cgroup samples from a privileged sidecar (the image has no shell)."""

    def __init__(self, cid):
        loop = (f"D=/sys/fs/cgroup/docker/{cid}; while true; do P=$(head -1 $D/cgroup.procs 2>/dev/null); "
                "echo S $(cat $D/memory.current 2>/dev/null || echo 0) "
                "$(grep '^anon ' $D/memory.stat 2>/dev/null | cut -d' ' -f2) "
                "$(grep '^oom_kill ' $D/memory.events 2>/dev/null | cut -d' ' -f2) "
                "$(grep VmHWM /proc/$P/status 2>/dev/null | awk '{print $2}') "
                "$(grep VmRSS /proc/$P/status 2>/dev/null | awk '{print $2}'); sleep 0.2; done")
        self.p = subprocess.Popen(["docker", "exec", SIDE, "sh", "-c", loop], stdout=subprocess.PIPE,
                                  text=True)
        self.cid = cid
        self.lock = threading.Lock()
        self.last = {}
        self.marks = []
        self.samples = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            p = line.split()
            if len(p) < 4 or p[0] != "S":
                continue
            try:
                s = {"t": time.time(), "cur": int(p[1]) / 1048576, "anon": int(p[2]) / 1048576,
                     "oom_kill": int(p[3])}
                if len(p) >= 6:
                    s["hwm"], s["rss"] = int(p[4]) / 1024, int(p[5]) / 1024
            except ValueError:
                continue
            with self.lock:
                self.last = s
                self.samples.append(s)

    def window(self, t0, t1):
        with self.lock:
            w = [s for s in self.samples if t0 <= s["t"] <= t1]
        if not w:
            return {}
        return {"n": len(w), "anon_max": max(s["anon"] for s in w), "cur_max": max(s["cur"] for s in w),
                "rss_max": max(s.get("rss", 0) for s in w), "hwm_max": max(s.get("hwm", 0) for s in w),
                "oom_kill_max": max(s["oom_kill"] for s in w), "anon_start": w[0]["anon"]}

    def clear_hwm(self):
        sh("docker", "exec", SIDE, "sh", "-c",
           f"P=$(head -1 /sys/fs/cgroup/docker/{self.cid}/cgroup.procs); echo 5 > /proc/$P/clear_refs",
           check=False)

    def wal_mib(self):
        out = sh("docker", "exec", SIDE, "sh", "-c",
                 f"P=$(head -1 /sys/fs/cgroup/docker/{self.cid}/cgroup.procs); du -sm /proc/$P/root/data/wal",
                 check=False).split()
        return int(out[0]) if out and out[0].isdigit() else None


def fmt(w):
    return (f"anon max {w.get('anon_max', 0):.0f} MiB (start {w.get('anon_start', 0):.0f}), "
            f"memory.current max {w.get('cur_max', 0):.0f}, VmRSS max {w.get('rss_max', 0):.0f}, "
            f"VmHWM {w.get('hwm_max', 0):.0f}, oom_kill {w.get('oom_kill_max', '?')}, samples {w.get('n', 0)}")


# ---------------------------------------------------------------- phases
BASE_ENV = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_LOCAL_MODE": "true",
            "ZO_LOCAL_MODE_STORAGE": "disk", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
            "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_TELEMETRY": "false", "ZO_INGEST_ALLOWED_UPTO": "25"}


def run_o2(mem, extra=None, old=None):
    """(Re)creates the OpenObserve container on the same data volume."""
    if old:
        old.p.kill()
    sh("docker", "rm", "-f", O2, check=False)
    env = dict(BASE_ENV, **(extra or {}))
    args = ["docker", "run", "-d", "--name", O2, f"--memory={mem}", f"--memory-swap={mem}",
            "--cpuset-cpus=0-7", "--restart", "unless-stopped", "-v", f"{VOL}:/data", "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, IMG)
    if not healthy(300):
        print(sh("docker", "logs", O2, check=False)[-3000:])
        sys.exit("openobserve did not start")
    cid = sh("docker", "inspect", "-f", "{{.Id}}", O2)
    print(f"\n#### openobserve --memory={mem}, env:",
          json.dumps({k: v for k, v in env.items() if "ROOT" not in k}))
    logs = subprocess.run(["docker", "logs", O2], capture_output=True, text=True)
    for line in (logs.stdout + logs.stderr).splitlines():
        if "System info" in line or "Caches info" in line:
            print("  startup log:", line.split("openobserve: ")[-1][:200])
    return Sampler(cid)


def warm_up():
    """After a restart, waits until a cheap query answers fast (spike 3 saw ~590 s stalls)."""
    t0 = time.time()
    while time.time() - t0 < 900:
        end = int(time.time() * 1e6)
        q0 = time.time()
        s, _ = Conn(30).req("POST", "/api/default/_search?type=logs", {"query": {
            "sql": 'SELECT count(*) AS n FROM "journal"', "start_time": end - 3600 * 10**6,
            "end_time": end, "from": 0, "size": 1}})
        if s == 200 and time.time() - q0 < 5:
            print(f"  warm-up: cheap query fast after {time.time() - t0:.0f}s", flush=True)
            return
        time.sleep(5)
    print("  warm-up: still slow after 900s", flush=True)


def settle(sm, label, secs=60):
    time.sleep(secs)
    print(f"  {label}: wal {sm.wal_mib()} MiB; last 10 s {fmt(sm.window(time.time() - 10, time.time()))}",
          flush=True)


def rounds(sm, tag):
    a, _, _ = round_(sm, f"{tag}A cold 24h", 24)
    b, _, _ = round_(sm, f"{tag}B warm 24h", 24)
    if not (a and b):
        round_(sm, f"{tag}D 6h", 6)
        round_(sm, f"{tag}E 1h", 1)
    round_(sm, f"{tag}C two tabs 24h (informational)", 24, copies=2)
    return a and b


def ingest(sm):
    rng = random.Random(42)
    t_end = int(time.time() * 1e6)
    t_begin = t_end - 23 * 3600 * 10**6
    n_nomad = int(TOTAL * NOMAD_SHARE)
    steps = n_nomad // BATCH
    j_per = (TOTAL - n_nomad) // steps
    span = (t_end - t_begin) // steps
    conn = Conn(120)
    sent = {"nomad": 0, "journal": 0}
    failed = {"nomad": 0, "journal": 0}
    nbytes, paused, t0 = 0, 0.0, time.time()
    for k in range(steps):
        a, b = t_begin + k * span, t_begin + (k + 1) * span
        for stream, n in (("nomad", BATCH), ("journal", j_per)):
            batch = rows(rng, stream, n, a, b)
            payload = json.dumps(batch)
            nbytes += len(payload)
            s, txt = conn.req("POST", f"/api/default/{stream}/_json", batch)
            ok = 0
            if s == 200:
                try:
                    st = json.loads(txt)["status"][0]
                    ok, bad = st.get("successful", 0), st.get("failed", 0)
                    failed[stream] += bad
                except Exception:
                    failed[stream] += n
            else:
                failed[stream] += n
                if failed[stream] <= 3 * n:
                    print(f"  ingest {stream} HTTP {s}: {txt[:200]}", flush=True)
                healthy()
            sent[stream] += ok
        while sm.last.get("anon", 0) > 2000:
            time.sleep(0.5)
            paused += 0.5
        if k % 200 == 0:
            el = time.time() - t0
            print(f"  ingest {k}/{steps}: {sum(sent.values())} lines, {el:.0f}s, "
                  f"anon {sm.last.get('anon', 0):.0f} MiB, paused {paused:.0f}s", flush=True)
    el = time.time() - t0
    print(f"ingest done: nomad {sent['nomad']}, journal {sent['journal']} accepted "
          f"(failed {failed}), {nbytes / 1e6:.0f} MB JSON, {el:.0f}s "
          f"({sum(sent.values()) / el:.0f} lines/s), throttled {paused:.0f}s", flush=True)
    return sent, failed, t0


def trickle(stop):
    rng = random.Random(7)
    conn = Conn(30)
    while not stop.is_set():
        now = int(time.time() * 1e6)
        for stream, n in (("nomad", 36), ("journal", 24)):
            conn.req("POST", f"/api/default/{stream}/_json", rows(rng, stream, n, now - 10**6, now))
        time.sleep(1)


def panels():
    srv = "task LIKE 'vault%' OR task LIKE 'registry%' OR task LIKE 'hermes%' OR task LIKE 'redis%'"
    five = "to_timestamp_micros(_timestamp) >= now() - interval '5 minutes'"
    q = {
        "S Log rate per service (1m)":
            f'SELECT histogram(_timestamp, \'1 minute\') AS t, task, count(*) AS n FROM "nomad" '
            f"WHERE ({srv}) GROUP BY t, task ORDER BY t",
        "S Error rate per service (5m)":
            f'SELECT histogram(_timestamp, \'5 minutes\') AS t, task, count(*) AS n FROM "nomad" '
            f"WHERE ({srv}) AND regexp_like(body, '{RX}') GROUP BY t, task ORDER BY t",
    }
    for svc, rx in (("hermes", RX), ("redis", RX), ("registry", RX_NARROW)):
        q[f"S {svc} logs"] = (f'SELECT _timestamp, host, task, body FROM "nomad" WHERE task LIKE '
                              f"'{svc}%' ORDER BY _timestamp DESC LIMIT 100")
        q[f"S {svc} error rate (5m)"] = (f'SELECT count(*) AS n FROM "nomad" WHERE task LIKE \'{svc}%\' '
                                         f"AND regexp_like(body, '{rx}') AND {five}")
    q["S vault logs"] = ('SELECT * FROM (SELECT _timestamp, host, unit AS src, body FROM "journal" '
                         "WHERE unit LIKE 'vault%' UNION ALL SELECT _timestamp, host, task AS src, body "
                         "FROM \"nomad\" WHERE task LIKE 'vault%') ORDER BY _timestamp DESC LIMIT 100")
    q["S vault error rate (5m)"] = (f'SELECT count(*) AS n FROM "journal" WHERE unit LIKE \'vault%\' '
                                    f"AND regexp_like(body, '{RX_NARROW}') AND {five}")
    q["C Errors in logs (1h)"] = (f'SELECT count(*) AS n FROM "nomad" WHERE regexp_like(body, \'{RX}\') '
                                  "AND to_timestamp_micros(_timestamp) >= now() - interval '1 hour'")
    q["C Log volume by task (per minute)"] = ('SELECT histogram(_timestamp, \'1 minute\') AS t, task, '
                                              'count(*) AS n FROM "nomad" GROUP BY t, task ORDER BY t')
    q["C Recent error logs (all tasks)"] = (f'SELECT _timestamp, host, task, body FROM "nomad" WHERE '
                                            f"regexp_like(body, '{RX}') ORDER BY _timestamp DESC LIMIT 100")
    return q


def one(name, sql, hours):
    end = int(time.time() * 1e6)
    body = {"query": {"sql": sql, "start_time": end - hours * 3600 * 10**6, "end_time": end,
                      "from": 0, "size": 100 if "LIMIT 100" in sql else 10000}}
    t0 = time.time()
    s, txt = Conn(600).req("POST", "/api/default/_search?type=logs&search_type=dashboards", body)
    dt = time.time() - t0
    hits, scan = None, None
    try:
        j = json.loads(txt)
        hits = len(j.get("hits", []))
        scan = j.get("scan_records")
        first = j.get("hits", [{}])[0] if hits else {}
    except Exception:
        first = txt[:160]
    return {"name": name, "status": s, "secs": dt, "hits": hits, "scan_records": scan,
            "first": str(first)[:120]}


def round_(sm, label, hours, copies=1):
    q = panels()
    jobs = [(n, s) for n, s in q.items()] * copies
    before = inspect()
    ook0 = sm.last.get("oom_kill", 0)
    sm.clear_hwm()
    time.sleep(1)
    t0 = time.time()
    with ThreadPoolExecutor(len(jobs)) as ex:
        res = list(ex.map(lambda j: one(j[0], j[1], hours), jobs))
    t1 = time.time()
    time.sleep(3)
    after = inspect()
    w = sm.window(t0, t1 + 3)
    restarts = after.get("restarts", 0) - before.get("restarts", 0)
    ok_http = all(r["status"] == 200 for r in res)
    passed = ok_http and restarts == 0 and w.get("oom_kill_max", 0) == ook0 \
        and w.get("anon_max", 1e9) < LIMIT_MIB and after.get("running") == "true"
    print(f"\n== round {label}: {len(jobs)} queries at once over {hours} h, wall {t1 - t0:.1f}s")
    for r in res[:len(q)]:
        print(f"  {r['status']} {r['secs']:6.2f}s hits {r['hits']} scan {r['scan_records']} | {r['name']}"
              f" | {r['first'] if r['status'] != 200 else ''}")
    if copies > 1:
        print(f"  (all {len(res)}: max {max(r['secs'] for r in res):.2f}s, "
              f"non-200 {sum(r['status'] != 200 for r in res)})")
    lg = subprocess.run(["docker", "logs", "--since", str(int(t0) - 1), O2], capture_output=True, text=True)
    peaks = [float(l.split("(")[-1].split(" MB")[0]) for l in (lg.stdout + lg.stderr).splitlines()
             if "DataFusion peak memory usage" in l and "MB)" in l]
    pools = sorted({l.split("memory_size: ")[-1].split()[0] for l in (lg.stdout + lg.stderr).splitlines()
                    if "memory_size: " in l})
    tps = sorted({l.split("target_partitions: ")[-1].split(",")[0] for l in (lg.stdout + lg.stderr).splitlines()
                  if "target_partitions: " in l})
    print(f"  target_partitions seen {tps}")
    print(f"  DataFusion peak memory per query (log): max {max(peaks, default=0):.0f} MB, "
          f"sum {sum(peaks):.0f} MB over {len(peaks)} plans; memory_size {pools}")
    print(f"  memory: {fmt(w)}; restarts +{restarts}; running {after.get('running')}; "
          f"OOMKilled {after.get('oomkilled')}")
    print(f"  round {label}: {'PASS' if passed else 'FAIL'}", flush=True)
    if after.get("running") != "true" or restarts:
        healthy(180)
        time.sleep(10)
    return passed, w, res


def logs_search(sm, label):
    """Logs page: the hits query and a count, sent together as the UI does."""
    jobs = [("L SELECT * nomad", 'SELECT * FROM "nomad" ORDER BY _timestamp DESC LIMIT 100'),
            ("L regexp_like count nomad", f'SELECT count(*) AS n FROM "nomad" WHERE regexp_like(body, \'{RX}\')')]
    before = inspect()
    ook0 = sm.last.get("oom_kill", 0)
    t0 = time.time()

    def q(j):
        end = int(time.time() * 1e6)
        body = {"query": {"sql": j[1], "start_time": end - 24 * 3600 * 10**6, "end_time": end,
                          "from": 0, "size": 100}}
        a = time.time()
        st, txt = Conn(600).req("POST", "/api/default/_search?type=logs&search_type=ui", body)
        try:
            jj = json.loads(txt)
            info = f"hits {len(jj.get('hits', []))} scan {jj.get('scan_records')} first {str(jj.get('hits', [{}])[0])[:80] if jj.get('hits') else ''}"
        except Exception:
            info = txt[:160]
        return {"name": j[0], "status": st, "secs": time.time() - a, "info": info}

    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(q, jobs))
    t1 = time.time()
    time.sleep(3)
    after = inspect()
    w = sm.window(t0, t1 + 3)
    restarts = after.get("restarts", 0) - before.get("restarts", 0)
    passed = all(r["status"] == 200 for r in res) and restarts == 0 \
        and w.get("oom_kill_max", 0) == ook0 and w.get("anon_max", 1e9) < LIMIT_MIB \
        and after.get("running") == "true"
    print(f"\n== round {label}: Logs page search over 24 h, wall {t1 - t0:.1f}s")
    for r in res:
        print(f"  {r['status']} {r['secs']:6.2f}s | {r['name']} | {r['info']}")
    print(f"  memory: {fmt(w)}; restarts +{restarts}; running {after.get('running')}; "
          f"OOMKilled {after.get('oomkilled')}")
    print(f"  round {label}: {'PASS' if passed else 'FAIL'}", flush=True)
    return passed, w, res


def series_run(sm, label, n, gap=60):
    out = []
    for i in range(1, n + 1):
        t_open = time.time()
        r = round_(sm, f"{label} open #{i}", 1)
        t_done = time.time()
        if i < n:
            time.sleep(max(0, gap - (t_done - t_open)))
        g = sm.window(t_done, time.time()) if i < n else {}
        out.append((r, g))
        print(f"  {label} #{i}: anon start {r[1].get('anon_start', 0):.0f} peak {r[1].get('anon_max', 0):.0f} "
              f"cur peak {r[1].get('cur_max', 0):.0f} MiB; between-open anon max {g.get('anon_max', 0):.0f}",
              flush=True)
    return out


def gap_min(sm, t0, t1):
    with sm.lock:
        w = [s["anon"] for s in sm.samples if t0 <= s["t"] <= t1]
    return min(w) if w else 0


def main():
    for c in (O2, SIDE):
        sh("docker", "rm", "-f", c, check=False)
    sh("docker", "volume", "rm", VOL, check=False)
    sh("docker", "run", "-d", "--name", SIDE, "--privileged", "--cgroupns=host", "--pid=host",
       "alpine:3.20", "sleep", "infinity")
    stop = threading.Event()
    try:
        sm = run_o2("3g", {"ZO_MAX_FILE_RETENTION_TIME": "60"})
        ingest(sm)
        t_wait = time.time()
        while time.time() - t_wait < 900:
            wal = sm.wal_mib()
            if wal is not None and wal < 20:
                break
            time.sleep(15)
        print(f"flushed after {time.time() - t_wait:.0f}s: wal {sm.wal_mib()} MiB", flush=True)
        threading.Thread(target=trickle, args=(stop,), daemon=True).start()
        sm = run_o2("1536m", old=sm)
        warm_up()
        settle(sm, "steady 1536m", 45)
        main_s = series_run(sm, "1h", 60)
        t_idle = time.time()
        time.sleep(600)
        idle = sm.window(t_idle, time.time())
        idle_min = gap_min(sm, t_idle, time.time())
        print(f"  idle 10 min: anon min {idle_min:.0f} max {idle.get('anon_max', 0):.0f}, "
              f"end {sm.last.get('anon', 0):.0f} MiB", flush=True)
        post = series_run(sm, "post-idle 1h", 10)
        settle(sm, "after all", 30)
        allr = main_s + post
        peaks = [round(r[1].get("anon_max", 0)) for r, _ in main_s]
        ppeaks = [round(r[1].get("anon_max", 0)) for r, _ in post]
        starts = [round(r[1].get("anon_start", 0)) for r, _ in allr]
        gaps = [round(g.get("anon_max", 0)) for _, g in allr]
        curs = [round(r[1].get("cur_max", 0)) for r, _ in allr]
        all_ok = all(r[0] for r, _ in allr)
        n200 = sum(q["status"] == 200 for r, _ in allr for q in r[2])
        nq = sum(len(r[2]) for r, _ in allr)
        mx = max(peaks + ppeaks)
        d = max(peaks[50:60]) - max(peaks[30:40])
        level = d <= 30
        fall = max(ppeaks) <= max(peaks[50:60])
        info = inspect()
        print("\n#### anon start per open (1-60, then post-idle 1-10):", starts)
        print("#### anon peak per open 1-60:", peaks)
        print("#### anon peak per post-idle open 1-10:", ppeaks)
        print("#### between-open anon max (after each open, until next):", gaps)
        print("#### memory.current peak per open:", curs)
        for a in range(0, 60, 10):
            print(f"#### max peak opens {a + 1}-{a + 10}: {max(peaks[a:a + 10])}")
        print(f"#### max peak post-idle: {max(ppeaks)}; idle anon min {idle_min:.0f} max {idle.get('anon_max', 0):.0f}")
        print(f"#### queries 200: {n200}/{nq}; all opens pass {all_ok}; max peak {mx}; container {info}")
        print(f"#### level-off: max(51-60) - max(31-40) = {d} -> {level}; post-idle <= 51-60: {fall}")
        good = all_ok and n200 == nq and mx < LIMIT_MIB and info.get("restarts", 1) == 0 \
            and info.get("oomkilled") == "false" and (level or fall)
        print(f"\nRESULT: {'PASS' if good else 'FAIL'}")
        return 0 if good else 1
    finally:
        stop.set()
        for c in (O2, SIDE):
            sh("docker", "rm", "-f", c, check=False)
        sh("docker", "volume", "rm", VOL, check=False)


if __name__ == "__main__":
    sys.exit(main())
