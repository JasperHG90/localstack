"""R1 + R2 spike for openobserve-databases-view.

R1: in ghcr.io/jasperhg90/openviking:v0.5.6-2, add opentelemetry-instrumentation-
psycopg and -dbapi at the venv's opentelemetry-instrumentation version (--no-deps,
--target site-packages), set PYTHONPATH to the auto_instrumentation folder, and
check (probe.py) that a process which then installs OpenViking's own
TracerProvider gets one CLIENT span per statement through psycopg_pool.
R2: those spans go over OTLP gRPC to a local OpenObserve Enterprise v1.2.0 (the
production digest and env, minus S3/OpenFGA); check /db_monitoring/databases and
/queries in the live tail and again after the 900 s rollup writes _o2_db_stats.

Invented names only: database quornelt, table zarqon.plimvet.
Exit 0 only when R1 and R2 both hold.
"""

import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OV_IMG = "ghcr.io/jasperhg90/openviking:v0.5.6-2"
O2_IMG = ("public.ecr.aws/zinclabs/openobserve-enterprise@sha256:"
          "fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc")
PG_IMG = "postgres:16-alpine"
NET, PG, O2, PORT = "spkdbv-net", "spkdbv-pg", "spkdbv-o2", 5098
SCRATCH = "/tmp/claude-1000/spike-dbview"
SP = "/app/.venv/lib/python3.13/site-packages"
USER, PW = "root@example.com", "Complexpass#123"
BASE = f"http://127.0.0.1:{PORT}"
AUTH = "Basic " + base64.b64encode(f"{USER}:{PW}".encode()).decode()
DB = "quornelt"
ROLLUP_WAIT = int(os.environ.get("ROLLUP_WAIT", "2100"))


def sh(*args, check=True):
    return subprocess.run(list(args), capture_output=True, text=True, check=check)


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", AUTH)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def cleanup():
    for c in (PG, O2):
        sh("docker", "rm", "-f", c, check=False)
    sh("docker", "network", "rm", NET, check=False)


def start():
    cleanup()
    sh("docker", "network", "create", NET)
    sh("docker", "run", "-d", "--name", PG, "--network", NET,
       "-e", "POSTGRES_USER=spk", "-e", "POSTGRES_PASSWORD=spkpw", "-e", f"POSTGRES_DB={DB}", PG_IMG)
    # Production env from deployments/applications/services/openobserve.hcl, minus the
    # S3, AWS and OpenFGA lines a laptop cannot reach. ZO_DB_MONITORING_* left unset on
    # purpose: production does not set them. Memory raised from 1024 to 1536 MiB.
    env = {"ZO_LOCAL_MODE": "true", "ZO_DATA_DIR": "/data/", "ZO_COMPACT_DATA_RETENTION_DAYS": "30",
           "ZO_DISK_CACHE_MAX_SIZE": "4096", "ZO_TELEMETRY": "false", "ZO_MMDB_DISABLE_DOWNLOAD": "true",
           "ZO_ROOT_USER_EMAIL": USER, "ZO_ROOT_USER_PASSWORD": PW}
    args = ["docker", "run", "-d", "--name", O2, "--network", NET, "--memory", "1536m",
            "-p", f"{PORT}:5080"]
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
    for _ in range(60):
        if sh("docker", "exec", PG, "pg_isready", "-U", "spk", "-d", DB, check=False).returncode == 0:
            break
        time.sleep(1)
    time.sleep(2)


def run_r1():
    inner = (
        f"V=$(ls -d {SP}/opentelemetry_instrumentation-*.dist-info | sed -E 's/.*-([^-]+)\\.dist-info/\\1/'); "
        "echo INSTRUMENTATION_VERSION=$V; "
        "/usr/local/bin/python3.13 -m pip --python /app/.venv/bin/python install -q --no-deps "
        "opentelemetry-instrumentation-psycopg==$V opentelemetry-instrumentation-dbapi==$V 2>&1 | grep -v notice; "
        f"ls -d {SP}/opentelemetry_instrumentation_*.dist-info; "
        f"cd /tmp && PYTHONPATH={SP}/opentelemetry/instrumentation/auto_instrumentation "
        "/app/.venv/bin/python /spike/probe.py"
    )
    p = sh("docker", "run", "--rm", "--network", NET, "-v", f"{SCRATCH}/probe.py:/spike/probe.py:ro",
           "-e", f"SPIKE_DSN=host={PG} port=5432 dbname={DB} user=spk password=spkpw",
           "-e", f"SPIKE_OTLP={O2}:5081", "-e", f"SPIKE_O2_CRED={USER}:{PW}",
           "--entrypoint", "sh", OV_IMG, "-c", inner, check=False)
    print("---- openviking container stdout ----\n" + p.stdout)
    print("---- openviking container stderr ----\n" + p.stderr)
    m = re.search(r"RESULT=(\{.*\})", p.stdout)
    if not m:
        print("R1: probe produced no RESULT")
        return False
    r = json.loads(m.group(1))
    n = r["executed"]
    ok = (r["client_spans"] == n and r["with_db_system_pg"] == n and r["with_db_name"] == n
          and r["with_db_statement"] == n and r["with_net_peer_name"] == n
          and r["statement_has_placeholder"] and not r["param_values_leaked"])
    print(f"R1 holds-not (spans as expected): {ok}  {r}")
    return ok


def target_install_check():
    """The plan's Dockerfile shape: pip --target into the venv, with and without --upgrade."""
    pkgs = "opentelemetry-instrumentation-psycopg==0.61b0 opentelemetry-instrumentation-dbapi==0.61b0"
    py = "/app/.venv/bin/python -c 'import opentelemetry.sdk.trace, opentelemetry.instrumentation.psycopg' 2>&1 | tail -1"
    for flags in ("--no-deps", "--no-deps --upgrade"):
        inner = (f"/usr/local/bin/python3.13 -m pip install -q {flags} --target {SP} {pkgs} 2>&1 | grep -i 'already exists'; "
                 f"echo IMPORT: $({py} || true); echo opentelemetry/: $(ls {SP}/opentelemetry)")
        p = sh("docker", "run", "--rm", "--entrypoint", "sh", OV_IMG, "-c", inner, check=False)
        print(f"pip --target {flags}:\n{p.stdout.strip()}")


def window():
    now = int(time.time() * 1_000_000)
    return now - 3 * 3600 * 1_000_000, now + 120 * 1_000_000


def dbm(ep, **extra):
    s, e = window()
    q = urllib.parse.urlencode({"start_time": s, "end_time": e, **extra})
    st, b = call("GET", f"/api/default/db_monitoring/{ep}?{q}")
    try:
        return st, json.loads(b)
    except ValueError:
        return st, b


def rows(body):
    if isinstance(body, dict):
        for k in ("hits", "data", "rows", "databases", "queries", "items", "list"):
            if isinstance(body.get(k), list):
                return body[k]
    return body if isinstance(body, list) else []


def check_pages(label):
    st, dbs = dbm("databases")
    print(f"[{label}] databases {st}: {json.dumps(dbs)[:1500]}")
    st2, inst = dbm("instances")
    print(f"[{label}] instances {st2}: {json.dumps(inst)[:1000]}")
    st3, qs = dbm("queries", system="postgresql")
    print(f"[{label}] queries {st3}: {json.dumps(qs)[:2000]}")
    text = json.dumps(dbs) + json.dumps(inst)
    db_ok = st == 200 and len(rows(dbs)) > 0 and "postgresql" in text and DB in text and PG in text
    q_ok = st3 == 200 and len(rows(qs)) > 0 and "plimvet" in json.dumps(qs)
    leaked = "secret-value" in json.dumps(qs)
    print(f"[{label}] database_row_ok={db_ok} query_rows={len(rows(qs))} query_ok={q_ok} values_leaked={leaked}")
    return db_ok and q_ok and not leaked


def streams():
    out = {}
    for t in ("logs", "metrics", "traces", "metadata"):
        st, b = call("GET", f"/api/default/streams?type={t}")
        if st == 200:
            out[t] = [x["name"] for x in json.loads(b).get("list", [])]
    return out


def sql(stream, stype, q):
    s, e = window()
    st, b = call("POST", f"/api/default/_search?type={stype}",
                 {"query": {"sql": q, "start_time": s, "end_time": e, "from": 0, "size": 50}})
    try:
        return st, json.loads(b)
    except ValueError:
        return st, b


def run_r2():
    time.sleep(15)
    print("streams:", streams())
    st, b = call("GET", "/api/default/streams/default/schema?type=traces")
    cols = sorted(f["name"] for f in json.loads(b).get("schema", [])) if st == 200 else b[:300]
    print("traces schema o2_db*/db* columns:", [c for c in cols if c.startswith(("o2_db", "db_", "net_"))])
    st, b = sql("default", "traces",
                "SELECT span_kind, o2_db_system, count(*) AS n FROM \"default\" GROUP BY span_kind, o2_db_system")
    print("span kinds x o2_db_system:", st, json.dumps(b.get("hits") if isinstance(b, dict) else b)[:600])
    live_ok = check_pages("live tail")

    rollup_ok = False
    t0 = time.time()
    stats_type = None
    while time.time() - t0 < ROLLUP_WAIT:
        found = {t: [n for n in names if "o2_db" in n] for t, names in streams().items()}
        stats_type = next((t for t, ns in found.items() if "_o2_db_stats" in ns), None)
        if stats_type:
            st, b = sql("_o2_db_stats", stats_type, "SELECT * FROM \"_o2_db_stats\"")
            hits = b.get("hits", []) if isinstance(b, dict) else []
            if hits:
                print(f"_o2_db_stats ({stats_type}) after {int(time.time() - t0)} s: {len(hits)} rows; "
                      f"first: {json.dumps(hits[0])[:1200]}")
                rollup_ok = check_pages("after rollup")
                break
        time.sleep(60)
    else:
        print(f"no _o2_db_stats rows within {ROLLUP_WAIT} s; streams: {streams()}")
    mem = sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", O2, check=False).stdout.strip()
    print("o2 memory now:", mem)
    print(f"R2 live_ok={live_ok} rollup_ok={rollup_ok}")
    return live_ok and (rollup_ok or ROLLUP_WAIT == 0)


def main():
    try:
        target_install_check()
        start()
        r1 = run_r1()
        r2 = run_r2()
        logs = sh("docker", "logs", O2, check=False)
        errs = [l for l in (logs.stdout + logs.stderr).splitlines() if "db_monitoring" in l or "dbm" in l.lower()]
        print("o2 log lines mentioning db monitoring:", errs[-15:])
        print(f"\nRESULT r1={r1} r2={r2}")
        return 0 if r1 and r2 else 1
    finally:
        if not os.environ.get("KEEP"):
            cleanup()


if __name__ == "__main__":
    sys.exit(main())
