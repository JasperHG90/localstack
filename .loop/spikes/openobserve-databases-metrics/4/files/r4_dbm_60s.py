"""openobserve-databases-metrics R4 mitigation: with collection_interval 60s, does the receiver load fit OpenObserve under 1536m?

The load harness of spike:openobserve-databases-view/4 (combined_1536.py), imported unchanged from the
repo copies: one day of invented logs (4.6M lines) loaded under 3g and flushed, a fresh production-env
container under --memory=1536m --memory-swap=1536m, a 60 lines/s trickle, a 4.5 h span backfill, live
psycopg CLIENT spans at 4.1/s, the _o2_db_stats rollup, 24 h Databases reads from two tabs every 30 s,
three 24 h opens of the 13 log panels and two tabs at once, twice.

Added for this ticket (receiver setup of spike:openobserve-databases-metrics/2, config as the plan names):
- in the 3g phase, beside the logs: one day of _o2_dbm_server query samples (ROWS_PER_POLL rows per 60 s
  poll, the receiver's record shape, instance firebat) and one day of the five postgresql_* metrics for
  N_DBS databases at 60 s;
- in the 1536m phase: a live postgres:18 with an otel_postgres pg_monitor login, ~40 backends (5 busy
  loops, 35 idle), scraped by contrib 0.166.0 under 128m (GOMEMLIMIT 100MiB, memory_limiter first) with
  only backends, connection.max, blks_hit, blks_read, deadlocks, query samples on, top_query off, and a
  resource processor setting server.address=firebat, service.instance.id=firebat:5432;
- each 30 s reader tick also reads the Metrics tab over 24 h per tab (Database load SQL, four PromQL
  panels as query_range, activity, instances, instance_metrics, badges), and the two-tab log steps run
  two Metrics-tab reads at the same moment.
Exit 0 iff spike 4's conditions hold (peak anon < 1380 over the 1536m phase, no OOM, no restart, all 200,
two rollups) and the collector ran, live firebat samples landed and every Metrics tab read was 200.
Invented names only.
"""

import importlib.util
import json
import random
import subprocess
import threading
import time
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

REPO = "/home/vscode/workspace/.loop/spikes"
SCRATCH = "/tmp/claude-1000/s/982613833943/scratchpad/spike-dbm-r4"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


r6 = load("r6", f"{REPO}/openobserve-logs/8/files/r6_1536.py")
db = load("db", f"{REPO}/openobserve-databases-view/2/files/dbload_spike.py")

r6.O2, r6.SIDE, r6.VOL, r6.PORT = "spkr4-o2", "spkr4-side", "spkr4-data", 15680
db.O2, db.SIDE, db.PORT = r6.O2, r6.SIDE, r6.PORT
db.BASE = f"http://127.0.0.1:{r6.PORT}"
r6.BASE_ENV["ZO_MMDB_DISABLE_DOWNLOAD"] = "true"
LIMIT = r6.LIMIT_MIB

NET, PG, COL = "spkr4-net", "spkr4-pg", "spkr4-col"
PG_IMG = "postgres:18-alpine"
COL_IMG = ("ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:"
           "3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f")
DBN, INST = "quornelt", "firebat"
ROWS_PER_POLL, POLL_S, N_DBS = 40, 60, 8
OTHER_DBS = ["plavrik", "dorsend", "mubrelt", "kestorn", "vilpard", "trunsek"]

COLLECTOR_YAML = """
receivers:
  postgresql:
    endpoint: {pg}:5432
    transport: tcp
    username: otel_postgres
    password: ${{env:PG_PW}}
    tls: {{insecure: true}}
    collection_interval: 60s
    metrics:
      postgresql.bgwriter.buffers.allocated: {{enabled: false}}
      postgresql.bgwriter.buffers.writes: {{enabled: false}}
      postgresql.bgwriter.checkpoint.count: {{enabled: false}}
      postgresql.bgwriter.duration: {{enabled: false}}
      postgresql.bgwriter.maxwritten: {{enabled: false}}
      postgresql.blocks_read: {{enabled: false}}
      postgresql.commits: {{enabled: false}}
      postgresql.database.count: {{enabled: false}}
      postgresql.db_size: {{enabled: false}}
      postgresql.index.scans: {{enabled: false}}
      postgresql.index.size: {{enabled: false}}
      postgresql.operations: {{enabled: false}}
      postgresql.replication.data_delay: {{enabled: false}}
      postgresql.rollbacks: {{enabled: false}}
      postgresql.rows: {{enabled: false}}
      postgresql.table.count: {{enabled: false}}
      postgresql.table.size: {{enabled: false}}
      postgresql.table.vacuum.count: {{enabled: false}}
      postgresql.wal.age: {{enabled: false}}
      postgresql.wal.lag: {{enabled: false}}
      postgresql.blks_hit: {{enabled: true}}
      postgresql.blks_read: {{enabled: true}}
      postgresql.deadlocks: {{enabled: true}}
    query_sample_collection:
      max_rows_per_query: 1000
    events:
      db.server.query_sample: {{enabled: true}}
      db.server.top_query: {{enabled: false}}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 100
    spike_limit_mib: 20
  resource:
    attributes:
      - {{key: server.address, value: {inst}, action: upsert}}
      - {{key: service.instance.id, value: "{inst}:5432", action: upsert}}
  batch:
    timeout: 5s
exporters:
  otlphttp/metrics:
    endpoint: http://{o2}:5080/api/default
    headers:
      Authorization: "{auth}"
  otlphttp/dbm:
    logs_endpoint: http://{o2}:5080/api/default/v1/logs
    headers:
      Authorization: "{auth}"
      stream-name: _o2_dbm_server
service:
  pipelines:
    metrics:
      receivers: [postgresql]
      processors: [memory_limiter, resource, batch]
      exporters: [otlphttp/metrics]
    logs:
      receivers: [postgresql]
      processors: [memory_limiter, resource, batch]
      exporters: [otlphttp/dbm]
"""

LOAD_SH = ("end=$(( $(date +%s) + {secs} )); while [ $(date +%s) -lt $end ]; do "
           "psql -U spk -d {db} -qAtc \"{sql}\" >/dev/null 2>&1; done")
LOAD_SQL = [
    "SELECT pg_sleep(1.5)",
    "SELECT count(*) FROM zarbok a JOIN zarbok b ON a.grp = b.grp WHERE a.id < 3000",
    "UPDATE zarbok SET val = md5(random()::text) WHERE id = (random()*9999)::int",
    "SELECT max(length(val)) FROM zarbok WHERE grp = (random()*50)::int",
    "SELECT pg_sleep(1.5)",
]
SAMPLE_Q = [
    "SELECT id, nolb, vrask FROM zarqon.plimvet WHERE id = ?",
    "SELECT count(*) FROM zarqon.trevask WHERE grenth = ?",
    "SELECT id, nolb FROM zarqon.mulbord WHERE grenth = ? ORDER BY plorv <=> ? LIMIT ?",
    "INSERT INTO zarqon.feskarn (id, nolb, vrask) VALUES (?, ?, ?) ON CONFLICT (id) DO UPDATE SET nolb = EXCLUDED.nolb",
    "UPDATE zarqon.dovlint SET vrask = ? WHERE id = ?",
    "COMMIT", "BEGIN", "SELECT ?",
]
WAITS = [("ClientRead", "Client"), ("", ""), ("DataFileRead", "IO"), ("WalSync", "IO"), ("transactionid", "Lock")]


def sh(*a, check=True):
    return r6.sh(*a, check=check)


def run(*a):
    return subprocess.run(a, capture_output=True, text=True)


def a_(k, v):
    if isinstance(v, bool):
        return {"key": k, "value": {"boolValue": v}}
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    if isinstance(v, float):
        return {"key": k, "value": {"doubleValue": v}}
    return {"key": k, "value": {"stringValue": v}}


RES = {"attributes": [a_("service.instance.id", f"{INST}:5432"), a_("server.address", INST), a_("server.port", 5432)]}
SCOPE = {"name": "github.com/open-telemetry/opentelemetry-collector-contrib/receiver/postgresqlreceiver",
         "version": "0.166.0"}


def sample_record(rng, ts_ns, pid):
    r = rng.random()
    state = "idle" if r < 0.6 else ("active" if r < 0.85 else "idle in transaction")
    we, wt = WAITS[0] if state != "active" else rng.choice(WAITS[1:])
    qs = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts_ns / 1e9 - rng.random() * 5)) + ".123456+00"
    attrs = [a_("db.system.name", "postgresql"), a_("db.namespace", DBN if pid % 4 else rng.choice(OTHER_DBS)),
             a_("db.query.text", rng.choice(SAMPLE_Q)), a_("user.name", "quornelt"),
             a_("postgresql.state", state), a_("postgresql.pid", pid),
             a_("postgresql.backend.connection.start", "2026-12-10T07:52:52Z"),
             a_("postgresql.application_name", ""), a_("postgresql.backend.type", "client backend"),
             a_("network.peer.address", f"10.0.0.{pid % 200}/32"), a_("network.peer.port", 40000 + pid),
             a_("postgresql.client_hostname", ""), a_("postgresql.query_start", qs),
             a_("postgresql.wait_event", we), a_("postgresql.wait_event_type", wt),
             a_("postgresql.query_id", ""), a_("postgresql.total_exec_time", round(rng.random() * 50, 3)),
             a_("postgresql.blocking.pids", "{}"), a_("postgresql.blocking.start_time", ""),
             a_("postgresql.blocking.wait_duration", 0), a_("postgresql.blocking.lock.mode", ""),
             a_("postgresql.blocking.lock.type", ""), a_("postgresql.blocking.lock.relation", ""),
             a_("postgresql.blocking.transaction.start_time", "")]
    return {"timeUnixNano": str(ts_ns), "body": {}, "attributes": attrs, "eventName": "db.server.query_sample"}


def backfill_dbm():
    """One day of query samples: ROWS_PER_POLL rows every POLL_S, 100 polls per request."""
    rng = random.Random(11)
    end = int(time.time()) - 120
    t, sent, bad, nbytes, t0 = end - 24 * 3600 + 600, 0, 0, 0, time.time()
    while t < end:
        recs = []
        for p in range(100):
            ts = t + p * POLL_S
            if ts >= end:
                break
            recs += [sample_record(rng, ts * 10**9 + i * 1000, 1000 + i) for i in range(ROWS_PER_POLL)]
        body = json.dumps({"resourceLogs": [{"resource": RES, "scopeLogs": [{"scope": SCOPE, "logRecords": recs}]}]})
        nbytes += len(body)
        st, b = db.call("POST", "/api/default/v1/logs", raw=body.encode(),
                        ctype="application/json")
        sent += len(recs)
        if st != 200:
            bad += 1
            if bad < 3:
                print("dbm backfill non-200:", st, b[:200], flush=True)
        t += 100 * POLL_S
    print(f"dbm backfill: {sent} sample rows, {nbytes / 1e6:.0f} MB, {bad} non-200, {time.time() - t0:.0f}s",
          flush=True)


def backfill_dbm_streamname():
    # db.call has no header hook; OpenObserve takes the stream from the stream-name header.
    import urllib.request
    orig = db.call

    def call(method, path, body=None, timeout=120, raw=None, ctype="application/json"):
        req = urllib.request.Request(db.BASE + path, method=method, data=raw)
        req.add_header("Authorization", db.AUTH)
        req.add_header("Content-Type", ctype)
        if path.endswith("/v1/logs"):
            req.add_header("stream-name", "_o2_dbm_server")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()[:300]
        except Exception as e:
            return 0, repr(e)[:200]
    db.call = call
    try:
        backfill_dbm()
    finally:
        db.call = orig


def backfill_metrics():
    """One day of the five postgresql_* metrics at 10 s for N_DBS databases, one request per hour."""
    end = int(time.time()) - 120
    start = end - 24 * 3600 + 600
    dbs = [DBN] + OTHER_DBS + ["postgres"]
    rng = random.Random(5)
    cum = {(d, m): 0 for d in dbs for m in ("hit", "read", "dl")}
    sent, bad = 0, 0
    for h0 in range(start, end, 3600):
        ts = list(range(h0, min(h0 + 3600, end), POLL_S))
        rms = []
        for d in dbs[:N_DBS]:
            back, hit, rd, dl = [], [], [], []
            for t in ts:
                cum[(d, "hit")] += rng.randint(500, 5000)
                cum[(d, "read")] += rng.randint(0, 50)
                cum[(d, "dl")] += 1 if rng.random() < 0.0005 else 0
                tn = str(t * 10**9)
                back.append({"timeUnixNano": tn, "asInt": str(rng.randint(1, 12))})
                hit.append({"startTimeUnixNano": str(start * 10**9), "timeUnixNano": tn, "asInt": str(cum[(d, "hit")])})
                rd.append({"startTimeUnixNano": str(start * 10**9), "timeUnixNano": tn, "asInt": str(cum[(d, "read")])})
                dl.append({"startTimeUnixNano": str(start * 10**9), "timeUnixNano": tn, "asInt": str(cum[(d, "dl")])})

            def s(name, pts, unit):
                return {"name": name, "unit": unit, "sum": {"dataPoints": pts, "aggregationTemporality": 2,
                                                            "isMonotonic": True}}
            rms.append({"resource": {"attributes": RES["attributes"] + [a_("postgresql.database.name", d)]},
                        "scopeMetrics": [{"scope": SCOPE, "metrics": [
                            {"name": "postgresql.backends", "unit": "1", "sum": {"dataPoints": back,
                             "aggregationTemporality": 2, "isMonotonic": False}},
                            s("postgresql.blks_hit", hit, "{blks_hit}"), s("postgresql.blks_read", rd, "{blks_read}"),
                            s("postgresql.deadlocks", dl, "{deadlock}")]}]})
        rms.append({"resource": RES, "scopeMetrics": [{"scope": SCOPE, "metrics": [
            {"name": "postgresql.connection.max", "unit": "{connections}", "gauge": {"dataPoints": [
                {"timeUnixNano": str(t * 10**9), "asInt": "100"} for t in ts]}}]}]})
        st, b = db.call("POST", "/api/default/v1/metrics", raw=json.dumps({"resourceMetrics": rms}).encode())
        sent += len(ts) * (4 * N_DBS + 1)
        if st != 200:
            bad += 1
            if bad < 3:
                print("metrics backfill non-200:", st, b[:300], flush=True)
    print(f"metrics backfill: {sent} points, {bad} non-200", flush=True)


def start_pg():
    sh("docker", "run", "-d", "--name", PG, "--network", NET, "-e", "POSTGRES_USER=spk",
       "-e", "POSTGRES_PASSWORD=spkpw", "-e", f"POSTGRES_DB={DBN}", PG_IMG,
       "postgres", "-c", "max_connections=100")
    for _ in range(60):
        if run("docker", "exec", PG, "pg_isready", "-h", "127.0.0.1", "-U", "spk", "-d", DBN).returncode == 0:
            break
        time.sleep(1)
    time.sleep(2)

    def psql(sql, d=DBN):
        return sh("docker", "exec", PG, "psql", "-v", "ON_ERROR_STOP=1", "-U", "spk", "-d", d, "-Atc", sql)
    psql("CREATE ROLE otel_postgres LOGIN PASSWORD 'monpw' IN ROLE pg_monitor")
    psql("CREATE TABLE zarbok(id int primary key, grp int, val text); "
         "INSERT INTO zarbok SELECT g, g % 50, md5(g::text) FROM generate_series(1,10000) g")
    for d in OTHER_DBS:
        psql(f"CREATE DATABASE {d}")


def start_pg_load(secs):
    for sql in LOAD_SQL:
        sh("docker", "exec", "-d", PG, "sh", "-c", LOAD_SH.format(secs=secs, db=DBN, sql=sql))
    for i in range(35):
        d = DBN if i % 4 else OTHER_DBS[i % len(OTHER_DBS)]
        sh("docker", "exec", "-d", PG, "sh", "-c", f"(echo 'SELECT 1;'; sleep {secs}) | psql -U spk -d {d} -q")


def start_collector():
    with open(f"{SCRATCH}/collector.yaml", "w") as f:
        f.write(COLLECTOR_YAML.format(pg=PG, inst=INST, o2=r6.O2, auth=r6.AUTH))
    sh("docker", "run", "-d", "--name", COL, "--network", NET, "--memory", "128m", "--memory-swap", "128m",
       "-e", "GOMEMLIMIT=100MiB", "-e", "PG_PW=monpw",
       "-v", f"{SCRATCH}/collector.yaml:/etc/otelcol/config.yaml:ro", COL_IMG, "--config=/etc/otelcol/config.yaml")


def search(sql, hours=24):
    now = int(time.time() * 1e6)
    return db.call("POST", "/api/default/_search?type=logs",
                   {"query": {"sql": sql, "start_time": now - hours * 3600 * 10**6, "end_time": now + 60 * 10**6,
                              "from": 0, "size": 30000}})


def load_sql():
    where = ["o2_dbm_kind = 'activity'", "(o2_dbm_session_state IS NULL OR o2_dbm_session_state NOT LIKE 'idle%')",
             "o2_dbm_engine = 'postgresql'", f"o2_dbm_instance = '{INST}'", f"o2_dbm_database = '{DBN}'"]
    seg = "COALESCE(o2_dbm_wait_event, 'CPU')"
    return ("SELECT ts, segment, SUM(cnt) * 1.0 / MAX(polls) AS sessions FROM (SELECT ts, segment, cnt, "
            "MAX(rnk) OVER (PARTITION BY ts) AS polls FROM (SELECT ts, segment, poll, cnt, DENSE_RANK() OVER "
            "(PARTITION BY ts ORDER BY poll) AS rnk FROM (SELECT histogram(_timestamp) AS ts, "
            f"{seg} AS segment, o2_dbm_timestamp AS poll, COUNT(*) AS cnt FROM \"_o2_dbm_server\" WHERE "
            f"{' AND '.join(where)} GROUP BY histogram(_timestamp), {seg}, o2_dbm_timestamp) AS b) AS w) AS x "
            "GROUP BY ts, segment ORDER BY ts ASC LIMIT 30000")


def promql():
    sel = 'service_instance_id=~"(\\\\[)?%s(\\\\])?(:[0-9]+)?"' % INST
    hit = f"sum(rate(postgresql_blks_hit{{{sel}}}[5m]))"
    rd = f"sum(rate(postgresql_blks_read{{{sel}}}[5m]))"
    return {"connections": f'sum by (service_instance_id, postgresql_database_name) (postgresql_backends{{{sel},postgresql_database_name="{DBN}"}})',
            "connectionLimit": f"max by (service_instance_id) (postgresql_connection_max{{{sel}}})",
            "cacheHitRatio": f"{hit} / ({hit} + {rd})",
            "deadlocks": f"sum by (service_instance_id) (rate(postgresql_deadlocks{{{sel}}}[5m]))"}


def metrics_tab(tab):
    now = int(time.time())
    out = []

    def rec(name, st, t0, n):
        out.append({"tab": tab, "ep": name, "status": st, "secs": time.time() - t0, "rows": n})
    t0 = time.time()
    st, b = search(load_sql())
    try:
        n = len(json.loads(b).get("hits", []))
    except ValueError:
        n = -1
    rec("load", st, t0, n)
    for name, q in promql().items():
        t0 = time.time()
        st, b = db.call("GET", "/api/default/prometheus/api/v1/query_range?" + urllib.parse.urlencode(
            {"query": q, "start": now - 86400, "end": now, "step": "2m"}))
        try:
            n = sum(len(r.get("values", [])) for r in json.loads(b)["data"]["result"])
        except (ValueError, KeyError, TypeError):
            n = -1
        rec(name, st, t0, n)
    q = {"start_time": (now - 86400) * 10**6, "end_time": now * 10**6, "system": "postgresql",
         "instance": INST, "namespace": DBN}
    for ep in ("activity", "instances", "instance_metrics", "badges"):
        t0 = time.time()
        st, b = db.call("GET", f"/api/default/db_monitoring/{ep}?" + urllib.parse.urlencode(q))
        try:
            j = json.loads(b)
            n = len(j.get("hits", [])) if isinstance(j, dict) and isinstance(j.get("hits"), list) else 0
        except ValueError:
            n = -1
        rec(ep, st, t0, n)
    return out


def last10(sm):
    w = sm.window(time.time() - 10, time.time())
    return w.get("anon_max", 0), w.get("cur_max", 0)


def cleanup():
    for c in (COL, PG, r6.O2, r6.SIDE):
        sh("docker", "rm", "-f", c, check=False)
    sh("docker", "network", "rm", NET, check=False)
    sh("docker", "volume", "rm", r6.VOL, check=False)


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    sh("docker", "run", "-d", "--name", r6.SIDE, "--privileged", "--cgroupns=host", "--pid=host",
       "alpine:3.20", "sleep", "infinity")
    stop_logs, stop_spans, stop_reads = threading.Event(), threading.Event(), threading.Event()
    try:
        start_pg()
        sm = r6.run_o2("3g", {"ZO_MAX_FILE_RETENTION_TIME": "60"})
        r6.ingest(sm)
        backfill_dbm_streamname()
        backfill_metrics()
        t_wait = time.time()
        while time.time() - t_wait < 900:
            wal = sm.wal_mib()
            if wal is not None and wal < 20:
                break
            time.sleep(15)
        print(f"flushed after {time.time() - t_wait:.0f}s: wal {sm.wal_mib()} MiB", flush=True)
        threading.Thread(target=r6.trickle, args=(stop_logs,), daemon=True).start()

        sm = r6.run_o2("1536m", old=sm)
        sh("docker", "network", "connect", NET, r6.O2)
        t_phase = time.time()
        start_pg_load(5400)
        start_collector()
        r6.warm_up()
        time.sleep(30)
        t = time.time()
        time.sleep(60)
        idle = sm.window(t, time.time())
        print(f"\nIDLE 60 s (log trickle, collector live): {r6.fmt(idle)}", flush=True)
        st, b = db.call("GET", "/api/default/streams?type=metrics")
        try:
            print("metrics streams:", sorted(x["name"] for x in json.loads(b)["list"]), flush=True)
        except (ValueError, KeyError):
            print("metrics streams:", st, b[:200])

        t = time.time()
        sent, bad = db.backfill(sm)
        bfw = sm.window(t, time.time())
        print(f"BACKFILL {db.BACKFILL_S} s of spans: {sent} spans in {time.time() - t:.0f} s, {bad} non-200; "
              f"{r6.fmt(bfw)}", flush=True)
        time.sleep(30)

        counts = {"db": 0, "bg": 0, "bad": 0}
        t_live = time.time()
        threading.Thread(target=db.live_sender, args=(stop_spans, (db.DB_RATE, db.BG_RATE), counts),
                         daemon=True).start()
        reads, mreads = [], []

        def reader():
            while not stop_reads.is_set():
                with ThreadPoolExecutor(4) as ex:
                    a = ex.map(db.read_pages, ("A", "B"))
                    m = ex.map(metrics_tab, ("A", "B"))
                    for r in a:
                        reads.extend(r)
                    for r in m:
                        mreads.extend(r)
                stop_reads.wait(30)

        threading.Thread(target=reader, daemon=True).start()
        before = {w for w, _ in db.stats_windows()}
        print(f"LIVE start: rollup windows before live {len(before)}", flush=True)
        rollup_seen = []

        def wait_rollups(n, deadline):
            while time.time() < deadline:
                for w, c in [(w, c) for w, c in db.stats_windows() if w not in before]:
                    if w not in [x[0] for x in rollup_seen]:
                        rollup_seen.append((w, c))
                        print(f"  rollup window {w} landed ({c} rows) at live+{time.time() - t_live:.0f}s; "
                              f"last 10 s anon/cur {last10(sm)}", flush=True)
                if len(rollup_seen) >= n:
                    return True
                time.sleep(20)
            return False

        def two_tabs(label):
            with ThreadPoolExecutor(2) as ex:
                f = ex.submit(lambda: [x for t in ("C", "D") for x in metrics_tab(t)])
                res = r6.round_(sm, label, 24, copies=2)
                mreads.extend(f.result())
            return res

        steps = []
        got1 = wait_rollups(1, t_live + 35 * 60)
        print(f"live until rollup 1 ({time.time() - t_live:.0f}s): {r6.fmt(sm.window(t_live, time.time()))}",
              flush=True)
        if got1:
            for i in (1, 2, 3):
                steps.append((f"open #{i} 24h", r6.round_(sm, f"open #{i} 24h", 24)))
                time.sleep(30)
                print(f"  between steps, last 10 s anon/cur: {last10(sm)}", flush=True)
            steps.append(("two tabs+metrics 24h", two_tabs("two tabs+metrics 24h")))
            time.sleep(30)
            print(f"  between steps, last 10 s anon/cur: {last10(sm)}", flush=True)
        got2 = got1 and wait_rollups(2, t_live + 55 * 60)
        if got2:
            steps.append(("two tabs+metrics rollup 2", two_tabs("two tabs+metrics rollup 2")))
            time.sleep(30)
        stop_reads.set()
        stop_spans.set()
        time.sleep(5)
        livew = sm.window(t_live, time.time())
        phase = sm.window(t_phase, time.time())
        ins = r6.inspect()
        col = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}} {{.RestartCount}}", COL,
                 check=False).split()
        st, b = search(f"SELECT o2_dbm_kind, count(*) AS n FROM \"_o2_dbm_server\" WHERE o2_dbm_instance = '{INST}' "
                       f"AND _timestamp > {int((time.time() - 600) * 1e6)} GROUP BY o2_dbm_kind", hours=1)
        try:
            live_rows = {h["o2_dbm_kind"]: h["n"] for h in json.loads(b)["hits"]}
        except (ValueError, KeyError, TypeError):
            live_rows = {"err": f"{st} {b[:200]}"}
        st, b = search(f"SELECT count(*) AS n FROM \"_o2_dbm_server\"")
        day_rows = b[:200]
        st, b = db.call("GET", "/api/default/streams?type=logs")
        try:
            log_streams = sorted(x["name"] for x in json.loads(b)["list"])
        except (ValueError, KeyError):
            log_streams = b[:200]
        st, b = db.call("GET", "/api/default/streams?type=metrics")
        try:
            met_streams = sorted(x["name"] for x in json.loads(b)["list"])
        except (ValueError, KeyError):
            met_streams = b[:200]
        colstats = run("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", COL).stdout.strip()
        collog = run("docker", "logs", COL)
        colerr = [l for l in (collog.stdout + collog.stderr).splitlines() if '"error"' in l or "\terror\t" in l]
        print(f"\nLIVE {time.time() - t_live:.0f}s ({counts['db']} db spans, {counts['bg']} bg spans, "
              f"{counts['bad']} non-200): {r6.fmt(livew)}")
        print(f"WHOLE 1536m phase: {r6.fmt(phase)} | docker {ins}")
        print(f"rollups since live: {rollup_seen}")
        print(f"collector: running/oomkilled/restarts {col}, mem {colstats}, error lines {len(colerr)}")
        for l in colerr[:5]:
            print("   ", l[:300])
        print(f"_o2_dbm_server firebat rows in last 10 min by kind: {live_rows}; whole day: {day_rows}")
        print(f"log streams: {log_streams}")
        print(f"metrics streams: {met_streams}")
        for ep in ("databases", "queries"):
            r = [x for x in reads if x["ep"] == ep]
            print(f"{ep}: {len(r)} reads, statuses {sorted({x['status'] for x in r})}, "
                  f"max {max((x['secs'] for x in r), default=0):.2f}s, rows last {r[-1]['rows'] if r else None}")
        for ep in ("load", *promql(), "activity", "instances", "instance_metrics", "badges"):
            r = [x for x in mreads if x["ep"] == ep]
            print(f"metrics tab {ep}: {len(r)} reads, statuses {sorted({x['status'] for x in r})}, "
                  f"max {max((x['secs'] for x in r), default=0):.2f}s, rows last {r[-1]['rows'] if r else None}")
        print("\n#### summary: step, pass, anon start, anon peak, memory.current peak, slowest s")
        print(f"   idle              anon {idle.get('anon_max', 0):.0f}  cur {idle.get('cur_max', 0):.0f}")
        print(f"   backfill          peak {bfw.get('anon_max', 0):.0f}  cur {bfw.get('cur_max', 0):.0f}")
        for name, (ok, w, res) in steps:
            print(f"   {name:26} {'PASS' if ok else 'FAIL'}  start {w.get('anon_start', 0):5.0f}  "
                  f"peak {w.get('anon_max', 0):5.0f}  cur {w.get('cur_max', 0):5.0f}  "
                  f"slowest {max(r['secs'] for r in res):6.2f}")
        reads_ok = bool(reads) and all(x["status"] == 200 for x in reads)
        mreads_ok = bool(mreads) and all(x["status"] == 200 for x in mreads)
        load_pts = [x["rows"] for x in mreads if x["ep"] == "load"]
        dbm_ok = (col[:2] == ["true", "false"] and live_rows.get("activity", 0) > 0
                  and bool(load_pts) and min(load_pts) > 0)
        good = (got2 and len(steps) == 5 and all(ok for _, (ok, _, _) in steps) and reads_ok and mreads_ok
                and dbm_ok and phase.get("anon_max", 1e9) < LIMIT and phase.get("oom_kill_max", 1) == 0
                and ins.get("restarts", 1) == 0 and ins.get("oomkilled") == "false")
        print(f"\nRESULT: {'PASS' if good else 'FAIL'} rollups={len(rollup_seen)} reads_ok={reads_ok} "
              f"metrics_reads_ok={mreads_ok} dbm_ok={dbm_ok} load_points_min={min(load_pts, default=0)} "
              f"phase_peak_anon={phase.get('anon_max', 0):.0f} (limit {LIMIT})")
        return 0 if good else 1
    finally:
        stop_reads.set()
        stop_spans.set()
        stop_logs.set()
        cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
