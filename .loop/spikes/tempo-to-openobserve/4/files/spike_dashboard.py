"""Risk R1: can OpenObserve Enterprise v1.2.0 hold the five OpenViking panels as
a dashboard pushed idempotently from a JSON file?

Local docker only, invented data. Starts Postgres + OpenFGA v1.23.0 +
OpenObserve Enterprise v1.2.0 with OpenFGA on, ingests synthetic OpenViking-like
spans, probes the raw dashboards API (id, duplicates, hash on PUT, title filter,
delete), pushes openviking.dashboard.json twice with openobserve_push_dashboard.sh,
runs every panel's SQL through _search?type=traces, and checks a built-in viewer
and an o2oi_ ingestion token against the dashboards API. Exits 0 only when every
check passes.
"""

import json
import os
import random
import subprocess
import sys
import time

HERE = "/tmp/claude-1000/s/894204347013/scratchpad/spike-dash"
sys.path.insert(0, HERE)
from common import O2_ENT, ROOT, call, check, results, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N = "spkdash-net", "spkdash-pg", "spkdash-fga", "spkdash-o2"
PORT, FGA_PORT = 15293, 18293
BASE = f"http://127.0.0.1:{PORT}"
DASH = f"{HERE}/openviking.dashboard.json"
PUSH = f"{HERE}/openobserve_push_dashboard.sh"
FOLDER = "OpenViking"
VIEW = ("view@example.com", "View#pass12345678")
EDIT = ("edit@example.com", "Edit#pass12345678")


def cleanup():
    sh("docker", "rm", "-f", O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def attr(k, v):
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    return {"key": k, "value": {"stringValue": v}}


def spans(now_us):
    rng = random.Random(7)
    out = []
    for i in range(60):
        start = now_us - (60 - i) * 120_000_000
        tid = f"{rng.getrandbits(128):032x}"
        rows = [
            ("ov_retrieval.fuse_keywords", rng.randint(1, 20) * 1000,
             {"ov_retrieval.outcome": rng.choice(["ran", "skipped_no_terms"]),
              "ov_retrieval.keyword_hits": rng.randint(0, 30)}),
            ("ov_retrieval.diversify", rng.randint(1, 10) * 1000,
             {"ov_retrieval.outcome": rng.choice(["ran", "skipped_small_pool"])}),
            ("ov_postgres.select", rng.randint(1, 200) * 1000, {"ov_postgres.rows": rng.randint(0, 50)}),
            ("ov_postgres.upsert", rng.randint(1, 40) * 1000, {"ov_postgres.rows": rng.randint(1, 5)}),
        ]
        for j, (name, dur, attrs) in enumerate(rows):
            s = start + j * 300_000
            out.append({"traceId": tid, "spanId": f"{rng.getrandbits(64):016x}", "name": name,
                        "kind": 1, "startTimeUnixNano": str(s * 1000),
                        "endTimeUnixNano": str((s + dur) * 1000),
                        "attributes": [attr(k, v) for k, v in attrs.items()], "status": {}})
    return out


def search(who, sql, start, end):
    s, b = call(BASE, "POST", "/api/default/_search?type=traces&search_type=dashboards", who,
                {"query": {"sql": sql, "start_time": start, "end_time": end, "from": 0, "size": 1000}})
    return s, (json.loads(b).get("hits", []) if s == 200 else b)


def push():
    env = dict(os.environ, O2_EMAIL=ROOT[0], O2_PASSWORD=ROOT[1])
    r = subprocess.run([PUSH, BASE, FOLDER, DASH], capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def folder_id():
    _, b = call(BASE, "GET", "/api/v2/default/folders/dashboards", ROOT)
    return next((f["folderId"] for f in json.loads(b)["list"] if f["name"] == FOLDER), None)


def in_folder(fid):
    _, b = call(BASE, "GET", f"/api/default/dashboards?folder={fid}", ROOT)
    return json.loads(b)["dashboards"]


def raw_api_probes():
    print("--- raw dashboards API", flush=True)
    body = {"version": 8, "dashboardId": "ov-chosen-id", "title": "probe", "description": "",
            "tabs": [{"tabId": "default", "name": "Default", "panels": []}], "variables": {"list": []}}
    s, b = call(BASE, "POST", "/api/default/dashboards?folder=default", ROOT, body)
    j = json.loads(b) if s == 200 else {}
    pid, phash = j.get("v8", {}).get("dashboardId"), j.get("hash")
    print("   POST response keys:", sorted(j), "dashboardId:", pid, "hash:", phash)
    check("POST creates (200)", s == 200, f"{s} {b[:200]}")
    check("POST ignores the dashboardId we chose", pid and pid != "ov-chosen-id", pid)
    s, b = call(BASE, "POST", "/api/default/dashboards?folder=default", ROOT, body)
    pid2 = json.loads(b).get("v8", {}).get("dashboardId") if s == 200 else None
    check("second POST with the same title makes a duplicate", s == 200 and pid2 != pid, f"{s} {pid2}")
    s, b = call(BASE, "GET", "/api/default/dashboards?folder=default&title=rob", ROOT)
    titles = [d["title"] for d in json.loads(b)["dashboards"]]
    check("list ?title= is a substring filter", titles.count("probe") == 2, titles)
    s, b = call(BASE, "GET", f"/api/default/dashboards/{pid}?folder=default", ROOT)
    check("GET one dashboard 200 with hash", s == 200 and json.loads(b).get("hash") == phash, f"{s} {b[:160]}")
    upd = dict(body, dashboardId=pid, title="probe-renamed")
    s, b = call(BASE, "PUT", f"/api/default/dashboards/{pid}?folder=default", ROOT, upd)
    check("PUT without hash refused", s >= 400, f"{s} {b[:160]}")
    s, b = call(BASE, "PUT", f"/api/default/dashboards/{pid}?folder=default&hash=1", ROOT, upd)
    check("PUT with stale hash 409", s == 409, f"{s} {b[:160]}")
    s, b = call(BASE, "PUT", f"/api/default/dashboards/{pid}?folder=default&hash={phash}", ROOT, upd)
    nj = json.loads(b) if s == 200 else {}
    check("PUT with current hash 200, same id, new hash",
          s == 200 and nj.get("v8", {}).get("dashboardId") == pid and nj.get("hash") != phash,
          f"{s} id={nj.get('v8', {}).get('dashboardId')} hash={nj.get('hash')}")
    s, b = call(BASE, "PUT", "/api/default/dashboards/ov-chosen-id?folder=default&hash=1", ROOT, upd)
    check("PUT to an id that was never minted 404", s == 404, f"{s} {b[:120]}")
    for d in (pid, pid2):
        s, b = call(BASE, "DELETE", f"/api/default/dashboards/{d}?folder=default", ROOT)
        check(f"DELETE {d} 200", s == 200, f"{s} {b[:120]}")
    s, b = call(BASE, "POST", "/api/v2/default/folders/dashboards", ROOT,
                {"folderId": "chosen", "name": "probe-folder", "description": ""})
    fj = json.loads(b) if s == 200 else {}
    check("folder POST mints its own folderId", s == 200 and fj.get("folderId") != "chosen", f"{s} {b[:160]}")
    s, b = call(BASE, "POST", "/api/v2/default/folders/dashboards", ROOT, {"name": "probe-folder", "description": ""})
    check("folder name is unique (400 on repeat)", s == 400, f"{s} {b[:160]}")
    call(BASE, "DELETE", f"/api/v2/default/folders/dashboards/{fj.get('folderId')}", ROOT)


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "O2_OPENFGA_ENABLED": "true",
           "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(4)

    now_us = time.time_ns() // 1000
    sp = spans(now_us)
    s, b = call(BASE, "POST", "/api/default/v1/traces", ROOT, {"resourceSpans": [{
        "resource": {"attributes": [attr("service.name", "openviking")]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": sp}]}]})
    check(f"ingest {len(sp)} spans", s == 200, f"{s} {b[:200]}")
    start, end = now_us - 3 * 3600 * 1_000_000, now_us + 600_000_000
    for _ in range(30):
        s, hits = search(ROOT, 'SELECT count(*) AS n FROM "default"', start, end)
        if s == 200 and hits and hits[0]["n"] >= len(sp):
            break
        time.sleep(1)
    print("rows in stream:", hits)

    raw_api_probes()

    print("--- push the file twice", flush=True)
    rc, out = push()
    check("first push exit 0", rc == 0, out)
    fid = folder_id()
    first = [d for d in in_folder(fid) if d["title"] == "OpenViking retrieval"]
    check("first push: one dashboard in folder", len(first) == 1, [(d["dashboard_id"], d["hash"]) for d in first])
    rc, out = push()
    check("second push exit 0 (replaced, not created)", rc == 0 and "replacing" in out, out)
    second = [d for d in in_folder(fid) if d["title"] == "OpenViking retrieval"]
    check("second push: still one dashboard, same id",
          len(second) == 1 and second[0]["dashboard_id"] == first[0]["dashboard_id"],
          [(d["dashboard_id"], d["hash"]) for d in second])
    print("   hash after identical PUT changed:", first[0]["hash"] != second[0]["hash"])
    _, b = call(BASE, "GET", "/api/v2/default/folders/dashboards", ROOT)
    check("only one OpenViking folder", sum(f["name"] == FOLDER for f in json.loads(b)["list"]) == 1, b[:200])
    rc, out = push()
    check("third push still exit 0", rc == 0, out)

    did = second[0]["dashboard_id"]
    s, b = call(BASE, "GET", f"/api/default/dashboards/{did}?folder={fid}", ROOT)
    got = json.loads(b) if s == 200 else {}
    v8 = got.get("v8") or {}
    panels = [p for t in v8.get("tabs", []) for p in t["panels"]]
    print("   GET top-level keys:", sorted(got), "version:", got.get("version"))
    check("GET returns v8 with all five panels", s == 200 and got.get("version") == 8 and len(panels) == 5,
          f"{s} panels={len(panels)}")
    want = json.load(open(DASH))
    kept = all(p["queries"][0]["query"] == w["queries"][0]["query"] and p["layout"] == w["layout"]
               for p, w in zip(panels, want["tabs"][0]["panels"]))
    check("stored panels keep the file's SQL and layout", kept)
    print("   stored panel 1 fields:", json.dumps(panels[0]["queries"][0]["fields"])[:600])
    unknown = sorted(set(want) - set(v8))
    print("   top-level keys of the file that the server dropped:", unknown)

    print("--- every panel's SQL through _search?type=traces", flush=True)
    for p in panels:
        sql = p["queries"][0]["query"]
        s, hits = search(ROOT, sql, start, end)
        cols = sorted(hits[0]) if s == 200 and hits else None
        need = {"x_axis_1", "y_axis_1"} | ({"breakdown_1"} if p["queries"][0]["fields"]["breakdown"] else set())
        check(f"panel '{p['title']}' returns rows", s == 200 and hits and need <= set(cols),
              f"{s} rows={len(hits) if s == 200 else hits[:160]} cols={cols} first={hits[0] if s == 200 and hits else ''}")

    print("--- roles and the ingest token", flush=True)
    for who, role in ((VIEW, "viewer"), (EDIT, "editor")):
        s, b = call(BASE, "POST", "/api/default/users", ROOT, {"email": who[0], "password": who[1],
                    "first_name": role, "last_name": "x", "role": role})
        check(f"create built-in {role} user", s == 200, f"{s} {b[:160]}")
    time.sleep(3)
    s, b = call(BASE, "GET", f"/api/default/dashboards?folder={fid}", VIEW)
    check("viewer lists dashboards in the folder", s == 200 and did in b, f"{s} {b[:160]}")
    s, b = call(BASE, "GET", f"/api/default/dashboards/{did}?folder={fid}", VIEW)
    check("viewer GETs the dashboard", s == 200 and "Keyword pass outcome" in b, f"{s} {b[:160]}")
    s, hits = search(VIEW, panels[0]["queries"][0]["query"], start, end)
    check("viewer runs a panel query", s == 200 and hits, f"{s} {str(hits)[:160]}")
    vh = json.loads(b).get("hash") if s == 200 else ""
    s, b = call(BASE, "PUT", f"/api/default/dashboards/{did}?folder={fid}&hash={second[0]['hash']}", VIEW,
                dict(want, dashboardId=did))
    check("viewer PUT refused", s == 403, f"{s} {b[:160]}")
    s, b = call(BASE, "POST", f"/api/default/dashboards?folder={fid}", VIEW, want)
    check("viewer POST refused", s == 403, f"{s} {b[:160]}")
    s, b = call(BASE, "DELETE", f"/api/default/dashboards/{did}?folder={fid}", VIEW)
    check("viewer DELETE refused", s == 403, f"{s} {b[:160]}")
    s, b = call(BASE, "GET", f"/api/default/dashboards?folder={fid}", EDIT)
    print("   editor list dashboards:", s)
    s, b = call(BASE, "POST", f"/api/default/dashboards?folder={fid}", EDIT, dict(want, title="editor copy"))
    print("   editor POST dashboard:", s, b[:120])

    s, b = call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    check("create ingestion token (value not printed)", s == 200 and "o2oi_" in b, s)
    _, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    tok = next(t["token"] for t in json.loads(b)["data"] if t["name"] == "alloy")
    ing = ("alloy", tok)
    for method, path, body in (
            ("GET", f"/api/default/dashboards?folder={fid}", None),
            ("GET", f"/api/default/dashboards/{did}?folder={fid}", None),
            ("POST", f"/api/default/dashboards?folder={fid}", want),
            ("PUT", f"/api/default/dashboards/{did}?folder={fid}&hash={vh}", dict(want, dashboardId=did)),
            ("DELETE", f"/api/default/dashboards/{did}?folder={fid}", None),
            ("GET", "/api/v2/default/folders/dashboards", None)):
        s, b = call(BASE, method, path, ing, body)
        check(f"o2oi_ token {method} {path.split('?')[0]} 401", s == 401, f"{s} {b[:120]}")
    s, b = call(BASE, "POST", "/api/default/v1/traces", ing, {"resourceSpans": [{"resource": {}, "scopeSpans": [
        {"spans": spans(time.time_ns() // 1000)[:1]}]}]})
    check("o2oi_ token can still ingest", s == 200, f"{s} {b[:120]}")
    final = [d for d in in_folder(fid) if d["title"] == "OpenViking retrieval"]
    check("still one OpenViking dashboard at the end", len(final) == 1, len(final))


try:
    main()
finally:
    if "KEEP" not in sys.argv:
        cleanup()
print("image:", O2_ENT)
print("RESULT:", f"{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
