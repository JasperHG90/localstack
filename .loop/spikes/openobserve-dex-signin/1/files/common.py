"""Shared helpers for the openobserve-enterprise OpenFGA spikes (local docker only)."""

import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

O2_ENT = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
O2_OSS = "openobserve/openobserve:v1.2.0"
FGA = "openfga/openfga:v1.23.0"
PG = "alpine:3.20"
PG_BOOT = (
    "apk add -q --no-cache postgresql16 >/dev/null && mkdir -p /run/postgresql /pg "
    "&& chown postgres /run/postgresql /pg "
    "&& su postgres -c 'echo fgapw > /tmp/pw && initdb -D /pg/data -U openfga --pwfile=/tmp/pw "
    "--auth=scram-sha-256 >/dev/null' "
    "&& echo \"host all all 0.0.0.0/0 scram-sha-256\" >> /pg/data/pg_hba.conf "
    "&& su postgres -c 'exec postgres -D /pg/data -c listen_addresses=*' & "
    "sleep 1; while ! pg_isready -q -h 127.0.0.1 2>/dev/null; do sleep 1; done; "
    "PGPASSWORD=fgapw createdb -h 127.0.0.1 -U openfga openfga 2>/dev/null; wait"
)
ROOT = ("root@example.com", "Complexpass#123")
results = []


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"command failed: {' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def call(base, method, path, who=None, body=None, headers=None):
    req = urllib.request.Request(base + path, method=method)
    if who:
        tok = base64.b64encode(f"{who[0]}:{who[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {tok}")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=15) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:300]}", flush=True)


def wait_http(url, what, container, tries=90):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(1)
    print(logs(container)[-4000:])
    sys.exit(f"{what} did not start")


def logs(container):
    r = subprocess.run(["docker", "logs", container], capture_output=True, text=True)
    return r.stdout + r.stderr


def log_hits(container, keys, last=5):
    lines = logs(container).splitlines()
    for key in keys:
        hits = [l[:240] for l in lines if key in l]
        print(f"log '{key}' in {container}: {len(hits)}", *hits[-last:], sep="\n    ")


def start_pg_fga(net, pg, fga, fga_port):
    # Docker Hub pulls hang on this host, so postgres:16 is not available:
    # run PostgreSQL 16 from Alpine's package inside alpine:3.20 instead.
    sh("docker", "run", "-d", "--name", pg, "--network", net, PG, "sh", "-c", PG_BOOT)
    for _ in range(120):
        if subprocess.run(["docker", "exec", "-e", "PGPASSWORD=fgapw", pg, "psql", "-h", "127.0.0.1",
                           "-U", "openfga", "-d", "openfga", "-c", "select 1"],
                          capture_output=True).returncode == 0:
            break
        time.sleep(1)
    else:
        print(logs(pg)[-3000:])
        sys.exit("postgres did not start")
    print("postgres:", sh("docker", "exec", pg, "postgres", "--version").strip())
    uri = f"postgres://openfga:fgapw@{pg}:5432/openfga?sslmode=disable"
    out = subprocess.run(["docker", "run", "--rm", "--network", net, FGA, "migrate",
                          "--datastore-engine", "postgres", "--datastore-uri", uri],
                         capture_output=True, text=True)
    print("openfga migrate exit", out.returncode, (out.stdout + out.stderr).strip()[-400:])
    sh("docker", "run", "-d", "--name", fga, "--network", net, "-p", f"{fga_port}:8080",
       "-e", "OPENFGA_DATASTORE_ENGINE=postgres", "-e", f"OPENFGA_DATASTORE_URI={uri}",
       "-e", "OPENFGA_PLAYGROUND_ENABLED=false", FGA, "run")
    wait_http(f"http://127.0.0.1:{fga_port}/healthz", "openfga", fga)


def fga_state(fga_port):
    """Stores and, per store, how many authorization models and tuples it holds."""
    base = f"http://127.0.0.1:{fga_port}"
    s, b = call(base, "GET", "/stores")
    stores = json.loads(b).get("stores", []) if s == 200 else []
    out = []
    for st in stores:
        _, mb = call(base, "GET", f"/stores/{st['id']}/authorization-models")
        models = [m["id"] for m in json.loads(mb).get("authorization_models", [])]
        n, token = 0, ""
        while True:
            _, rb = call(base, "POST", f"/stores/{st['id']}/read",
                         body={"page_size": 100, "continuation_token": token} if token else {"page_size": 100})
            j = json.loads(rb)
            n += len(j.get("tuples", []))
            token = j.get("continuation_token") or ""
            if not token:
                break
        out.append({"id": st["id"], "name": st["name"], "models": len(models),
                    "latest_model": models[0] if models else None, "tuples": n})
    return out
