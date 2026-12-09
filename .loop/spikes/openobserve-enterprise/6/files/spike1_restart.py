"""Risk 1: does OpenObserve Enterprise v1.2.0 reuse its OpenFGA store and model
across restarts when OpenFGA v1.23.0 runs on Postgres 16?

Local docker only, invented users. Sets up a built-in viewer user and a user
bound to a custom read-only role, checks 403 on DELETE stream, POST users,
PUT role and 200 on search, then restarts OpenObserve, then OpenFGA, then both,
and repeats the checks plus the OpenFGA store/model/tuple counts after each.
Exits 0 only when every check passes in every phase and OpenFGA still holds
one store with the same id.
"""

import json
import sys
import time

from common import (FGA, O2_ENT, ROOT, call, check, fga_state, log_hits, results,
                    sh, start_pg_fga, wait_http)

NET, PGN, FGAN, O2N = "spk1fga-net", "spk1fga-pg", "spk1fga-fga", "spk1fga-o2"
PORT, FGA_PORT = 15291, 18291
BASE = f"http://127.0.0.1:{PORT}"
VIEW = ("view@example.com", "View#pass12345678")
READ = ("reader@example.com", "Read#pass12345678")


def cleanup():
    sh("docker", "rm", "-f", O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def o2_up():
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(4)


def span():
    return {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name",
            "value": {"stringValue": "spike"}}]}, "scopeSpans": [{"spans": [{
            "traceId": "5b8efff798038103d269b633813fc60c", "spanId": "eee19b7ec3c1b174",
            "name": "op", "kind": 1, "startTimeUnixNano": str(time.time_ns()),
            "endTimeUnixNano": str(time.time_ns() + 1_000_000)}]}]}]}


def checks(phase):
    print(f"--- checks: {phase}", flush=True)
    now_us = time.time_ns() // 1000
    q = {"query": {"sql": 'SELECT * FROM "default"', "start_time": now_us - 3_600_000_000,
                   "end_time": now_us + 60_000_000, "from": 0, "size": 10}}
    s, b = call(BASE, "GET", "/api/default/roles/reader/users", ROOT)
    check(f"{phase}: role reader still lists its user", s == 200 and READ[0] in b, f"{s} {b}")
    s, b = call(BASE, "GET", "/api/default/roles/reader/permissions", ROOT)
    check(f"{phase}: role reader keeps its permissions", s == 200 and "traces:default" in b, f"{s} {b}")
    s, b = call(BASE, "GET", "/api/default/users", ROOT)
    roles = {u["email"]: (u.get("role"), u.get("custom_role")) for u in json.loads(b).get("data", [])} if s == 200 else {}
    print(f"   users: {roles}")
    s, b = call(BASE, "GET", "/api/default/users", ROOT)
    for who in (VIEW, READ):
        u = who[0].split("@")[0]
        s, b = call(BASE, "POST", "/api/default/_search?type=traces", who, q)
        hits = len(json.loads(b).get("hits", [])) if s == 200 else None
        check(f"{phase}: {u} search traces 200", s == 200 and hits, f"{s} hits={hits} {b[:120]}")
        s, b = call(BASE, "DELETE", "/api/default/streams/default?type=traces", who)
        check(f"{phase}: {u} DELETE stream 403", s == 403, f"{s} {b}")
        s, b = call(BASE, "POST", "/api/default/users", who, {
            "email": "evil@example.com", "password": "Evil#pass12345678",
            "first_name": "e", "last_name": "x", "role": "admin"})
        check(f"{phase}: {u} POST users 403", s == 403, f"{s} {b}")
        s, b = call(BASE, "PUT", "/api/default/roles/reader", who, {
            "add": [{"object": "traces:default", "permission": "AllowAll"}],
            "remove": [], "add_users": [], "remove_users": []})
        check(f"{phase}: {u} PUT role 403", s == 403, f"{s} {b}")
    s, b = call(BASE, "GET", "/api/default/streams?type=traces", ROOT)
    check(f"{phase}: root still lists streams", s == 200, s)
    st = fga_state(FGA_PORT)
    print(f"   openfga stores: {st}", flush=True)
    return st


cleanup()
sh("docker", "network", "create", NET)
try:
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    print("openfga stores before OpenObserve:", fga_state(FGA_PORT))
    env = {
        "ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
        "ZO_DATA_DIR": "/data", "ZO_TELEMETRY": "false",
        "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080",
    }
    print("o2 env:", {k: ("<redacted>" if "PASSWORD" in k else v) for k, v in env.items()})
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    o2_up()
    first = fga_state(FGA_PORT)
    print("openfga stores after first OpenObserve start:", first)

    s, b = call(BASE, "POST", "/api/default/v1/traces", ROOT, span())
    check("root ingests a span", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/roles", ROOT, {"role": "reader"})
    check("create custom role reader", s == 200, f"{s} {b}")
    s, b = call(BASE, "PUT", "/api/default/roles/reader", ROOT, {
        "add": [{"object": "traces:default", "permission": "AllowGet"},
                {"object": "stream:_all_default", "permission": "AllowList"}],
        "remove": [], "add_users": [], "remove_users": []})
    check("grant reader read on traces", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/users", ROOT, {
        "email": READ[0], "password": READ[1], "first_name": "r", "last_name": "x",
        "role": "user", "custom_role": ["reader"]})
    check("create user bound to reader", s == 200, f"{s} {b}")
    s, b = call(BASE, "POST", "/api/default/users", ROOT, {
        "email": VIEW[0], "password": VIEW[1], "first_name": "v", "last_name": "x",
        "role": "viewer"})
    check("create built-in viewer user", s == 200, f"{s} {b}")
    time.sleep(3)
    base_state = checks("fresh")

    sh("docker", "restart", O2N)
    o2_up()
    s1 = checks("after OpenObserve restart")

    sh("docker", "restart", FGAN)
    wait_http(f"http://127.0.0.1:{FGA_PORT}/healthz", "openfga", FGAN)
    time.sleep(3)
    s2 = checks("after OpenFGA restart (OpenObserve kept running)")

    sh("docker", "stop", O2N, FGAN)
    sh("docker", "start", FGAN)
    wait_http(f"http://127.0.0.1:{FGA_PORT}/healthz", "openfga", FGAN)
    sh("docker", "start", O2N)
    o2_up()
    s3 = checks("after both stopped and started")

    ids = [[x["id"] for x in s] for s in (base_state, s1, s2, s3)]
    check("one store, same id in every phase", all(i == ids[0] and len(i) == 1 for i in ids), ids)
    print("models per phase:", [[x["models"] for x in s] for s in (base_state, s1, s2, s3)])
    print("tuples per phase:", [[x["tuples"] for x in s] for s in (base_state, s1, s2, s3)])
    log_hits(O2N, ("panicked", "store id is", "write_auth_models", "OFGA", "ERROR"), last=12)
finally:
    if "KEEP" not in sys.argv:
        cleanup()

print("images:", O2_ENT, FGA, "PostgreSQL 16 from alpine:3.20 apk postgresql16")
print("RESULT:", f"{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
