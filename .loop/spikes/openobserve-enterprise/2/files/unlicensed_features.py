"""Risk 2: without a license key, are SSO and custom roles on in Enterprise v1.2.0?

Runs OpenObserve Enterprise v1.2.0 with no O2_LICENSE_KEY, beside an OpenFGA
server (Enterprise RBAC needs one: with O2_OPENFGA_ENABLED and no server the
process panics on start). Dex settings point at a Dex that does not exist, so
only the login redirect is checked, not a full sign-in.

Exits 0 only when every check passes: no license reported, roles API answers,
a custom role with read on the traces stream lets its user search but not
delete the stream, manage users or edit roles, and the SSO login redirect is
issued instead of a license 403.
"""

import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

O2 = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
FGA = "openfga/openfga:v1.23.0"
NET, O2N, FGAN, PORT = "spike-o2ent-net", "spike-o2ent", "spike-o2ent-fga", 5192
BASE = f"http://127.0.0.1:{PORT}"
ROOT = ("root@example.com", "Complexpass#123")
GRAF = ("graf@example.com", "Graf#pass12345678")
VIEW = ("view@example.com", "View#pass12345678")
results = []


def sh(*args, check=True):
    return subprocess.run(args, capture_output=True, text=True, check=check).stdout


def call(method, path, who=None, body=None):
    req = urllib.request.Request(BASE + path, method=method)
    if who:
        tok = base64.b64encode(f"{who[0]}:{who[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {tok}")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def check(name, ok, detail):
    results.append(ok)
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:300]}")


def cleanup():
    sh("docker", "rm", "-f", O2N, FGAN, check=False)
    sh("docker", "network", "rm", NET, check=False)


cleanup()
sh("docker", "network", "create", NET)
try:
    sh("docker", "run", "-d", "--name", FGAN, "--network", NET, FGA, "run")
    sh("docker", "run", "-d", "--name", O2N, "--network", NET,
       "-p", f"{PORT}:5080",
       "-e", f"ZO_ROOT_USER_EMAIL={ROOT[0]}", "-e", f"ZO_ROOT_USER_PASSWORD={ROOT[1]}",
       "-e", "ZO_DATA_DIR=/data",
       "-e", "O2_OPENFGA_ENABLED=true", "-e", f"O2_OPENFGA_BASE_URL=http://{FGAN}:8080",
       "-e", "O2_DEX_ENABLED=true", "-e", "O2_DEX_BASE_URL=http://dex.invalid:5556/dex",
       "-e", "O2_DEX_CLIENT_ID=o2", "-e", "O2_DEX_CLIENT_SECRET=s",
       "-e", f"O2_DEX_REDIRECT_URL={BASE}/config/redirect",
       "-e", f"O2_CALLBACK_URL={BASE}/web/cb", O2)
    for _ in range(60):
        if call("GET", "/healthz")[0] == 200:
            break
        time.sleep(1)
    time.sleep(3)  # OpenFGA model write finishes just after healthz

    s, b = call("GET", "/config")
    cfg = json.loads(b)
    print("config:", b)
    check("build is enterprise, sso_enabled true", cfg.get("build_type") == "enterprise"
          and cfg.get("sso_enabled") is True, {k: cfg.get(k) for k in
          ("build_type", "sso_enabled", "native_login_enabled", "telemetry_enabled")})

    s, b = call("GET", "/api/license", ROOT)
    lic = json.loads(b) if s == 200 else {}
    check("license API reports no key", s == 200 and lic.get("key") is None, b)

    s, b = call("GET", "/config/dex_login")
    check("SSO login redirect issued (no 403)", s == 200 and "/dex/auth?" in b, f"{s} {b}")

    span = {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name",
            "value": {"stringValue": "spike"}}]}, "scopeSpans": [{"spans": [{
            "traceId": "5b8efff798038103d269b633813fc60c", "spanId": "eee19b7ec3c1b174",
            "name": "op", "kind": 1, "startTimeUnixNano": str(time.time_ns()),
            "endTimeUnixNano": str(time.time_ns() + 1_000_000)}]}]}]}
    s, b = call("POST", "/api/default/v1/traces", ROOT, span)
    check("root ingests a span", s == 200, f"{s} {b}")

    s, b = call("GET", "/api/default/users/roles", ROOT)
    print("built-in roles:", b)
    s, b = call("GET", "/api/default/roles", ROOT)
    check("custom roles API answers", s == 200, f"{s} {b}")
    s, b = call("POST", "/api/default/roles", ROOT, {"role": "tracereader"})
    check("create custom role", s == 200, f"{s} {b}")
    s, b = call("PUT", "/api/default/roles/tracereader", ROOT, {
        "add": [{"object": "traces:default", "permission": "AllowGet"},
                {"object": "stream:_all_default", "permission": "AllowList"}],
        "remove": [], "add_users": [], "remove_users": []})
    check("grant read on traces stream", s == 200, f"{s} {b}")
    s, b = call("POST", "/api/default/users", ROOT, {
        "email": GRAF[0], "password": GRAF[1], "first_name": "g", "last_name": "x",
        "role": "user", "custom_role": ["tracereader"]})
    check("create user bound to custom role", s == 200, f"{s} {b}")
    s, b = call("POST", "/api/default/users", ROOT, {
        "email": VIEW[0], "password": VIEW[1], "first_name": "v", "last_name": "x",
        "role": "viewer"})
    check("create built-in viewer user", s == 200, f"{s} {b}")
    s, b = call("GET", "/api/default/roles/tracereader/users", ROOT)
    check("role lists its user", s == 200 and GRAF[0] in b, b)

    now_us = time.time_ns() // 1000
    q = {"query": {"sql": 'SELECT * FROM "default"', "start_time": now_us - 3_600_000_000,
                   "end_time": now_us + 60_000_000, "from": 0, "size": 10}}
    time.sleep(2)
    for who in (GRAF, VIEW):
        u = who[0].split("@")[0]
        s, b = call("POST", "/api/default/_search?type=traces", who, q)
        hits = len(json.loads(b).get("hits", [])) if s == 200 else None
        check(f"{u}: search traces", s == 200 and hits, f"{s} hits={hits}")
        s, b = call("DELETE", "/api/default/streams/default?type=traces", who)
        check(f"{u}: DELETE stream refused", s == 403, f"{s} {b}")
        s, b = call("POST", "/api/default/users", who, {
            "email": "evil@example.com", "password": "Evil#pass12345678",
            "first_name": "e", "last_name": "x", "role": "admin"})
        check(f"{u}: POST users refused", s == 403, f"{s} {b}")
        s, b = call("PUT", "/api/default/roles/tracereader", who, {
            "add": [{"object": "traces:default", "permission": "AllowAll"}],
            "remove": [], "add_users": [], "remove_users": []})
        check(f"{u}: edit role refused", s == 403, f"{s} {b}")
        s, b = call("POST", "/api/default/v1/traces", who, span)
        print(f"[info] {u}: ingest OTLP span -> {s}")

    r = subprocess.run(["docker", "logs", O2N], capture_output=True, text=True)
    logs = (r.stdout + r.stderr).splitlines()
    for key in ("panicked", "Features not included", "O2::ENT", "telemetry",
                "track event", "Fetching", "syncing built-in"):
        hits = [l[l.find(" ") + 1:][:220] for l in logs if key in l]
        print(f"log '{key}': {len(hits)}", *hits[:4], sep="\n    ")
    check("no panic in logs", not any("panicked" in l for l in logs), "")
finally:
    cleanup()

print("RESULT:", f"{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
