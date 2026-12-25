"""Risk 2: does OpenObserve Enterprise v1.2.0 start on data the open-source
v1.2.0 build wrote, with OpenFGA enabled for the first time, and keep root,
users, traces and an org ingestion token?

Local docker only, invented users. Phase 1 runs the OSS image on a named
volume (local disk storage, SQLite metadata), creates root, a second admin,
ingests spans and creates ingestion token `alloy`. Phase 2 stops it and starts
the Enterprise image on the same volume beside a fresh Postgres-backed OpenFGA.
Exits 0 only when root and the second admin can still manage users, the spans
are found, and the token still ingests (200) and still cannot search (401).
"""

import json
import sys
import time

from common import (FGA, O2_ENT, O2_OSS, ROOT, call, check, fga_state, log_hits,
                    results, sh, start_pg_fga, wait_http)

NET, PGN, FGAN, O2N, VOL = "spk2fga-net", "spk2fga-pg", "spk2fga-fga", "spk2fga-o2", "spk2fga-data"
PORT, FGA_PORT = 15292, 18292
BASE = f"http://127.0.0.1:{PORT}"
ADM = ("adm@example.com", "Adm#pass123456789")
TRACE_IDS = ["5b8efff798038103d269b633813fc60c", "6c9f0aa8a9149214e37ac744924ad71d"]


def cleanup():
    sh("docker", "rm", "-f", O2N, FGAN, PGN, check=False)
    sh("docker", "volume", "rm", VOL, check=False)
    sh("docker", "network", "rm", NET, check=False)


def run_o2(image, extra):
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
           "ZO_DATA_DIR": "/data/", "ZO_LOCAL_MODE": "true", "ZO_TELEMETRY": "false", **extra}
    print(f"{image} env:", {k: ("<redacted>" if "PASSWORD" in k else v) for k, v in env.items()})
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080",
            "-v", f"{VOL}:/data"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, image)
    wait_http(f"{BASE}/healthz", image, O2N)
    time.sleep(5)


def span(trace_id, name):
    return {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name",
            "value": {"stringValue": "spike"}}]}, "scopeSpans": [{"spans": [{
            "traceId": trace_id, "spanId": trace_id[:16], "name": name, "kind": 1,
            "startTimeUnixNano": str(time.time_ns()),
            "endTimeUnixNano": str(time.time_ns() + 1_000_000)}]}]}]}


def search(who):
    now_us = time.time_ns() // 1000
    q = {"query": {"sql": 'SELECT trace_id FROM "default"', "start_time": now_us - 3_600_000_000,
                   "end_time": now_us + 60_000_000, "from": 0, "size": 50}}
    s, b = call(BASE, "POST", "/api/default/_search?type=traces", who, q)
    ids = sorted({h.get("trace_id") for h in json.loads(b).get("hits", [])}) if s == 200 else None
    return s, ids, b


def users():
    s, b = call(BASE, "GET", "/api/default/users", ROOT)
    return s, {u["email"]: u.get("role") for u in json.loads(b).get("data", [])} if s == 200 else b


cleanup()
sh("docker", "network", "create", NET)
sh("docker", "volume", "create", VOL)
try:
    print("=== phase 1: open-source image")
    run_o2(O2_OSS, {})
    print("config:", {k: v for k, v in json.loads(call(BASE, "GET", "/config")[1]).items()
                      if k in ("build_type", "version")})
    s, b = call(BASE, "POST", "/api/default/users", ROOT, {
        "email": ADM[0], "password": ADM[1], "first_name": "a", "last_name": "x", "role": "admin"})
    check("oss: create second admin", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    check("oss: create ingestion token alloy", s == 200, f"{s} {b[:40]}...")
    tok = json.loads(b)["data"]["token"] if s == 200 else ""
    ALLOY = ("alloy", tok)
    s, b = call(BASE, "POST", "/api/default/v1/traces", ROOT, span(TRACE_IDS[0], "by-root"))
    check("oss: root ingests span 1", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/v1/traces", ALLOY, span(TRACE_IDS[1], "by-alloy"))
    check("oss: alloy token ingests span 2", s == 200, f"{s} {b}")
    time.sleep(3)
    s, ids, b = search(ROOT)
    check("oss: root finds both spans", ids == sorted(TRACE_IDS), f"{s} {ids}")
    print("oss users:", users())
    s, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    print("oss tokens:", [(t["name"], t.get("enabled")) for t in json.loads(b).get("data", [])])
    sh("docker", "stop", "-t", "30", O2N)
    print("oss logs tail:", sh("docker", "logs", "--tail", "3", O2N, check=False))
    sh("docker", "rm", O2N)

    print("=== phase 2: Enterprise image on the same volume, OpenFGA for the first time")
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    run_o2(O2_ENT, {"O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"})
    cfg = json.loads(call(BASE, "GET", "/config")[1])
    check("ent: build_type enterprise", cfg.get("build_type") == "enterprise", cfg.get("build_type"))
    print("openfga after first Enterprise start:", fga_state(FGA_PORT))
    s, u = users()
    check("ent: users kept, root is root, adm is admin",
          s == 200 and u.get(ROOT[0]) == "root" and u.get(ADM[0]) == "admin", u)
    s, ids, b = search(ROOT)
    check("ent: root finds both OSS spans", ids == sorted(TRACE_IDS), f"{s} {ids} {b[:120]}")
    s, ids, b = search(ADM)
    check("ent: second admin finds both spans", ids == sorted(TRACE_IDS), f"{s} {ids} {b[:120]}")
    for who, tag in ((ROOT, "root"), (ADM, "adm")):
        s, b = call(BASE, "POST", "/api/default/users", who, {
            "email": f"new-{tag}@example.com", "password": "New#pass123456789",
            "first_name": "n", "last_name": "x", "role": "viewer"})
        check(f"ent: {tag} can create a user", s == 200, f"{s} {b}")
        s, b = call(BASE, "GET", "/api/default/roles", who)
        check(f"ent: {tag} can list custom roles", s == 200, f"{s} {b[:120]}")
        s, b = call(BASE, "POST", "/api/default/roles", who, {"role": f"r{tag}"})
        check(f"ent: {tag} can create a custom role", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/v1/traces", ALLOY,
                span("7da01bb9ba25a325f48bd855a35be82e", "by-alloy-after-swap"))
    check("ent: alloy token still ingests 200", s == 200, f"{s} {b}")
    s, ids, b = search(ALLOY)
    check("ent: alloy token still 401 on search", s == 401, f"{s} {b[:120]}")
    s, b = call(BASE, "GET", "/api/default/users", ALLOY)
    check("ent: alloy token still 401 on users", s == 401, f"{s} {b[:120]}")
    s, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    print("ent tokens:", s, [(t["name"], t.get("enabled"), t.get("token") == tok)
                             for t in json.loads(b).get("data", [])] if s == 200 else b)
    s, b = call(BASE, "POST", "/auth/login", body={"name": ROOT[0], "password": ROOT[1]})
    check("ent: root native /auth/login", s == 200, f"{s} {b[:80]}")
    s, u = users()
    print("ent users after:", u)
    print("openfga at end:", fga_state(FGA_PORT))
    log_hits(O2N, ("panicked", "OFGA", "ERROR", "migrat"), last=10)
finally:
    if "KEEP" not in sys.argv:
        cleanup()

print("images:", O2_OSS, "then", O2_ENT, FGA, "PostgreSQL 16 from alpine:3.20 apk postgresql16")
print("RESULT:", f"{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
