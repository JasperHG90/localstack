"""R1/R3 spike: does the contrib postgresql receiver (0.166.0) fill OpenObserve
Enterprise v1.2.0's _o2_dbm_server and the Infra > Databases Metrics tab, and does
the Database load chart need pg_stat_statements?

Local only. Two Postgres 18 servers: `plain` (no pg_stat_statements) and `pss`
(shared_preload_libraries=pg_stat_statements). One collector scrapes both with a
pg_monitor login, query_sample_collection and top_query_collection on, the two
db.server.* events on. Logs go to OpenObserve with stream-name _o2_dbm_server (the
shape of OpenObserve's own collector recipe in its web bundle), metrics to the org.
Load: sessions running pg_sleep and joins on invented tables.

Then it reads what the Metrics tab reads: the Database load SQL copied from the
v1.2.0 chunk metricsPanels.43jUUHcd.js, the postgresql_* PromQL panels, and the
db_monitoring endpoints. Exit 0 only when the `plain` server (no
pg_stat_statements) has activity rows, a non-empty Database load chart and the
featured connections, connection limit and cache hit panels.
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SCRATCH = os.path.dirname(os.path.abspath(__file__))
NET = "spkdbm-net"
O2, PGP, PGS, COL = "spkdbm-o2", "spkdbm-pg-plain", "spkdbm-pg-pss", "spkdbm-col"
O2_IMG = ("public.ecr.aws/zinclabs/openobserve-enterprise@sha256:"
          "fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc")
COL_IMG = ("ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib@sha256:"
           "3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f")
PG_IMG = "postgres:18-alpine"
PORT = 5094
BASE = f"http://127.0.0.1:{PORT}"
USER, PW = "root@example.com", "Complexpass#123"
AUTH = "Basic " + base64.b64encode(f"{USER}:{PW}".encode()).decode()
DB = "quornelt"
LOAD_SECONDS = int(os.environ.get("SPIKE_LOAD_SECONDS", "200"))


def sh(*args, check=True):
    p = subprocess.run(args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{args[:4]} failed: {p.stderr[-800:]}")
    return p


def call(method, path, body=None, timeout=30):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def search(sql, start_us, end_us):
    s, b = call("POST", "/api/default/_search?type=logs",
                {"query": {"sql": sql, "start_time": start_us, "end_time": end_us, "from": 0, "size": 1000}})
    if s != 200:
        return s, b[:400]
    return s, json.loads(b).get("hits", [])


def psql(container, sql, user="spk", db=DB):
    return sh("docker", "exec", container, "psql", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", db, "-Atc", sql)


COLLECTOR_YAML = """
receivers:
  postgresql/plain:
    endpoint: {plain}:5432
    transport: tcp
    username: otelmon
    password: monpw
    databases: [{db}]
    tls: {{insecure: true}}
    collection_interval: 10s
    metrics:
      postgresql.blks_hit: {{enabled: true}}
      postgresql.blks_read: {{enabled: true}}
      postgresql.deadlocks: {{enabled: true}}
    query_sample_collection:
      max_rows_per_query: 1000
    top_query_collection:
      top_n_query: 200
      max_explain_each_interval: 200
      query_plan_cache_size: 1000
      collection_interval: 15s
    events:
      db.server.query_sample: {{enabled: true}}
      db.server.top_query: {{enabled: true}}
  postgresql/pss:
    endpoint: {pss}:5432
    transport: tcp
    username: otelmon
    password: monpw
    databases: [{db}]
    tls: {{insecure: true}}
    collection_interval: 10s
    metrics:
      postgresql.blks_hit: {{enabled: true}}
      postgresql.blks_read: {{enabled: true}}
      postgresql.deadlocks: {{enabled: true}}
    query_sample_collection:
      max_rows_per_query: 1000
    top_query_collection:
      top_n_query: 200
      max_explain_each_interval: 200
      query_plan_cache_size: 1000
      collection_interval: 15s
    events:
      db.server.query_sample: {{enabled: true}}
      db.server.top_query: {{enabled: true}}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 100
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
  file/raw:
    path: /out/raw_logs.json
service:
  pipelines:
    metrics:
      receivers: [postgresql/plain, postgresql/pss]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/metrics]
    logs:
      receivers: [postgresql/plain, postgresql/pss]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/dbm, file/raw]
"""

LOAD_SH = ("end=$(( $(date +%s) + {secs} )); while [ $(date +%s) -lt $end ]; do "
           "psql -U spk -d {db} -qAtc \"{sql}\" >/dev/null 2>&1; done")
LOAD_SQL = [
    "SELECT pg_sleep(1.5)",
    "SELECT count(*) FROM zarbok a JOIN zarbok b ON a.grp = b.grp WHERE a.id < 3000",
    "UPDATE zarbok SET val = md5(random()::text) WHERE id = (random()*9999)::int",
    "SELECT max(length(val)) FROM zarbok WHERE grp = (random()*50)::int",
]


def cleanup():
    for c in (COL, O2, PGP, PGS):
        sh("docker", "rm", "-f", c, check=False)
    sh("docker", "network", "rm", NET, check=False)


def setup():
    cleanup()
    sh("docker", "network", "create", NET)
    env = {"ZO_LOCAL_MODE": "true", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
           "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_TELEMETRY": "false", "ZO_MMDB_DISABLE_DOWNLOAD": "true",
           "O2_SERVICE_STREAMS_ENABLED": "false", "RUST_LOG": "warn",
           "ZO_ROOT_USER_EMAIL": USER, "ZO_ROOT_USER_PASSWORD": PW}
    args = ["docker", "run", "-d", "--name", O2, "--network", NET, "--memory", "1536m", "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_IMG)
    base_pg = ["docker", "run", "-d", "--network", NET, "-e", "POSTGRES_USER=spk",
               "-e", "POSTGRES_PASSWORD=spkpw", "-e", f"POSTGRES_DB={DB}"]
    sh(*base_pg, "--name", PGP, PG_IMG)
    sh(*base_pg, "--name", PGS, PG_IMG, "postgres", "-c", "shared_preload_libraries=pg_stat_statements",
       "-c", "pg_stat_statements.track=all")
    for c in (PGP, PGS):
        for _ in range(60):
            if sh("docker", "exec", c, "pg_isready", "-h", "127.0.0.1", "-U", "spk", "-d", DB,
                  check=False).returncode == 0:
                break
            time.sleep(1)
        psql(c, "CREATE ROLE otelmon LOGIN PASSWORD 'monpw' IN ROLE pg_monitor")
        psql(c, "CREATE TABLE zarbok(id int primary key, grp int, val text); "
                "INSERT INTO zarbok SELECT g, g % 50, md5(g::text) FROM generate_series(1,10000) g")
    psql(PGS, "CREATE EXTENSION pg_stat_statements")
    # The receiver's top-query read failed with only the quornelt copy (first dry run):
    # it reads pg_stat_statements on its default connection to the postgres database.
    psql(PGS, "CREATE EXTENSION pg_stat_statements", db="postgres")
    for c in (PGP, PGS):
        print(c, "extensions:", psql(c, "select string_agg(extname, ',') from pg_extension").stdout.strip(),
              "| preload:", psql(c, "show shared_preload_libraries").stdout.strip() or "(none)",
              "| otelmon in pg_monitor:", psql(c, "select pg_has_role('otelmon','pg_monitor','member')").stdout.strip())
    for _ in range(90):
        try:
            if urllib.request.urlopen(BASE + "/healthz", timeout=2).status == 200:
                break
        except Exception:
            time.sleep(1)
    os.makedirs(f"{SCRATCH}/out", exist_ok=True)
    os.chmod(f"{SCRATCH}/out", 0o777)
    with open(f"{SCRATCH}/collector.yaml", "w") as f:
        f.write(COLLECTOR_YAML.format(plain=PGP, pss=PGS, db=DB, o2=O2, auth=AUTH))
    sh("docker", "run", "-d", "--name", COL, "--network", NET,
       "-v", f"{SCRATCH}/collector.yaml:/etc/otelcol/config.yaml:ro", "-v", f"{SCRATCH}/out:/out",
       COL_IMG, "--config=/etc/otelcol/config.yaml")


def run_load():
    for c in (PGP, PGS):
        for sql in LOAD_SQL + LOAD_SQL[:1]:
            sh("docker", "exec", "-d", c, "sh", "-c", LOAD_SH.format(secs=LOAD_SECONDS, db=DB, sql=sql))
    print(f"load running {LOAD_SECONDS}s on both servers (5 sessions each)")
    time.sleep(LOAD_SECONDS + 20)


def raw_event_summary():
    names, keys, res_keys = {}, {}, {}
    path = f"{SCRATCH}/out/raw_logs.json"
    if not os.path.exists(path):
        print("raw: no file")
        return
    for line in open(path):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        for rl in d.get("resourceLogs", []):
            rk = tuple(sorted(a["key"] for a in rl.get("resource", {}).get("attributes", [])))
            for sl in rl.get("scopeLogs", []):
                for lr in sl.get("logRecords", []):
                    en = lr.get("eventName", "?")
                    names[en] = names.get(en, 0) + 1
                    keys.setdefault(en, set()).update(a["key"] for a in lr.get("attributes", []))
                    res_keys.setdefault(en, set()).add(rk)
    print("raw collector events by eventName:", names)
    for en in keys:
        print(f"  {en} attributes: {sorted(keys[en])}")
        print(f"  {en} resource attribute sets: {sorted(res_keys[en])}")


def check():
    now_us = int(time.time() * 1e6)
    start_us = now_us - 3600 * 10**6
    end_us = now_us + 60 * 10**6
    ok = {}

    s, b = call("GET", "/api/default/streams?type=logs")
    log_streams = sorted(x["name"] for x in json.loads(b).get("list", [])) if s == 200 else (s, b[:200])
    s, b = call("GET", "/api/default/streams?type=metrics")
    met_streams = sorted(x["name"] for x in json.loads(b).get("list", [])) if s == 200 else []
    print("logs streams:", log_streams)
    print(f"metrics streams ({len(met_streams)}):", met_streams)
    s, b = call("GET", "/api/default/streams/_o2_dbm_server/schema?type=logs")
    if s == 200:
        print("_o2_dbm_server schema:", sorted(f["name"] for f in json.loads(b).get("schema", [])))

    s, rows = search("SELECT o2_dbm_kind, o2_dbm_engine, o2_dbm_instance, o2_dbm_database, COUNT(*) AS n "
                     "FROM \"_o2_dbm_server\" GROUP BY o2_dbm_kind, o2_dbm_engine, o2_dbm_instance, o2_dbm_database",
                     start_us, end_us)
    print("_o2_dbm_server by kind/engine/instance/database:", s, rows)
    instances = sorted({r.get("o2_dbm_instance") for r in rows if isinstance(r, dict) and r.get("o2_dbm_instance")}) \
        if isinstance(rows, list) else []

    s, rows = search("SELECT o2_dbm_instance, o2_dbm_wait_event, o2_dbm_session_state, o2_dbm_fingerprint, "
                     "substr(o2_dbm_activity_query,1,60) AS q FROM \"_o2_dbm_server\" WHERE o2_dbm_kind = 'activity' "
                     "LIMIT 8", start_us, end_us)
    print("sample activity rows:", s, rows)
    s, rows = search("SELECT * FROM \"_o2_dbm_server\" WHERE o2_dbm_kind IS NULL OR o2_dbm_kind <> 'activity' LIMIT 3",
                     start_us, end_us)
    print("non-activity rows:", s, json.dumps(rows)[:3000])

    for inst in instances:
        where = ["o2_dbm_kind = 'activity'",
                 "(o2_dbm_session_state IS NULL OR o2_dbm_session_state NOT LIKE 'idle%')",
                 "o2_dbm_engine = 'postgresql'", f"o2_dbm_instance = '{inst}'", f"o2_dbm_database = '{DB}'"]
        seg = "COALESCE(o2_dbm_wait_event, 'CPU')"
        sql = ("SELECT ts, segment, SUM(cnt) * 1.0 / MAX(polls) AS sessions FROM (SELECT ts, segment, cnt, "
               "MAX(rnk) OVER (PARTITION BY ts) AS polls FROM (SELECT ts, segment, poll, cnt, DENSE_RANK() OVER "
               "(PARTITION BY ts ORDER BY poll) AS rnk FROM (SELECT histogram(_timestamp) AS ts, "
               f"{seg} AS segment, o2_dbm_timestamp AS poll, COUNT(*) AS cnt FROM \"_o2_dbm_server\" WHERE "
               f"{' AND '.join(where)} GROUP BY histogram(_timestamp), {seg}, o2_dbm_timestamp) AS b) AS w) AS x "
               "GROUP BY ts, segment ORDER BY ts ASC LIMIT 30000")
        s, rows = search(sql, start_us, end_us)
        n = len(rows) if isinstance(rows, list) else 0
        print(f"Database load chart [{inst}]: {s} {n} points; segments "
              f"{sorted({r['segment'] for r in rows}) if n else rows}; max sessions "
              f"{max((r['sessions'] for r in rows), default=None) if n else None}")
        ok[f"load:{inst}"] = n

    qs_base = {"start_time": start_us, "end_time": end_us, "system": "postgresql"}
    for inst in instances or [None]:
        for ep in ("server_samples", "server_queries", "activity", "instances", "instance_metrics", "badges",
                   "table_health", "queries"):
            p = dict(qs_base)
            if inst:
                p.update(instance=inst, namespace=DB)
            s, b = call("GET", f"/api/default/db_monitoring/{ep}?{urllib.parse.urlencode(p)}")
            try:
                j = json.loads(b)
                hits = j.get("hits") if isinstance(j, dict) else None
                info = {k: v for k, v in j.items() if k != "hits"} if isinstance(j, dict) else j
                nh = len(hits) if isinstance(hits, list) else None
            except ValueError:
                info, nh, hits = b[:200], None, None
            print(f"db_monitoring/{ep} [{inst}]: {s} hits={nh} meta={json.dumps(info)[:500]}")
            if hits:
                print(f"   first hit: {json.dumps(hits[0])[:700]}")
            ok[f"{ep}:{inst}"] = nh or 0

    q_end = now_us // 10**6
    for inst in instances:
        sel = 'service_instance_id=~"(\\\\[)?%s(\\\\])?(:[0-9]+)?"' % inst.replace(".", "\\\\.")
        hit = f"sum(rate(postgresql_blks_hit{{{sel}}}[5m]))"
        rd = f"sum(rate(postgresql_blks_read{{{sel}}}[5m]))"
        for label, q in (("connections", f'sum by (service_instance_id, postgresql_database_name) (postgresql_backends{{{sel},postgresql_database_name="{DB}"}})'),
                         ("connectionLimit", f"max by (service_instance_id) (postgresql_connection_max{{{sel}}})"),
                         ("cacheHitRatio", f"{hit} / ({hit} + {rd})"),
                         ("deadlocks", f"sum by (service_instance_id) (rate(postgresql_deadlocks{{{sel}}}[5m]))")):
            s, b = call("GET", "/api/default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": q_end}))
            res = json.loads(b).get("data", {}).get("result", []) if s == 200 else []
            print(f"Metrics tab panel {label} [{inst}]: {s} {len(res)} series {[(r['metric'], r['value'][1]) for r in res][:3] or b[:200]}")
            ok[f"panel:{label}:{inst}"] = len(res)
    for name in ("postgresql_backends", "postgresql_connection_max", "postgresql_blks_hit", "postgresql_blks_read",
                 "postgresql_deadlocks", "postgresql_replication_data_delay"):
        if name in met_streams:
            s, b = call("GET", f"/api/default/streams/{name}/schema?type=metrics")
            labels = sorted(f["name"] for f in json.loads(b).get("schema", [])) if s == 200 else s
            q = f"max by (service_instance_id, postgresql_database_name) ({name})"
            s, b = call("GET", "/api/default/prometheus/api/v1/query?" + urllib.parse.urlencode({"query": q, "time": q_end}))
            res = json.loads(b).get("data", {}).get("result", []) if s == 200 else b[:200]
            print(f"{name}: labels={labels}\n   promql {s}: {[(r['metric'], r['value'][1]) for r in res] if isinstance(res, list) else res}")
        else:
            print(f"{name}: no stream")
    return ok, instances


def collector_log_summary():
    log = sh("docker", "logs", COL, check=False)
    text = log.stdout + log.stderr
    lines = [l for l in text.splitlines() if ("error" in l.lower() or "warn" in l.lower())]
    print(f"collector warn/error lines: {len(lines)}")
    seen = set()
    for l in lines:
        key = l[60:200]
        if key in seen:
            continue
        seen.add(key)
        print("  ", l[:400])
        if len(seen) > 12:
            break


def main():
    try:
        setup()
        run_load()
        collector_log_summary()
        raw_event_summary()
        ok, instances = check()
        plain = [i for i in instances if "plain" in i]
        print("\ninstances:", instances)
        p0 = plain[0] if plain else None
        good = bool(plain) and all(ok.get(k, 0) > 0 for k in (
            f"load:{p0}", f"activity:{p0}", f"panel:connections:{p0}", f"panel:connectionLimit:{p0}",
            f"panel:cacheHitRatio:{p0}"))
        print("RESULT on plain (no pg_stat_statements): load chart, activity and featured metric panels filled:", good)
        print("   server_samples plain/pss:", ok.get(f"server_samples:{p0}"), ok.get("server_samples:spkdbm-pg-pss"),
              "| server_queries plain/pss:", ok.get(f"server_queries:{p0}"), ok.get("server_queries:spkdbm-pg-pss"))
        return 0 if good else 1
    finally:
        o2log = sh("docker", "logs", "--tail", "40", O2, check=False)
        print("o2 log tail:", (o2log.stdout + o2log.stderr)[-2500:])
        cleanup()


if __name__ == "__main__":
    sys.exit(main())
