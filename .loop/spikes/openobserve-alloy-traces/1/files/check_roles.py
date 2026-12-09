"""Which non-root OpenObserve v1.2.0 (OSS) role can ingest OTLP traces over Basic auth?

Boots the image on local disk, then as root:
  1. GET /config (build_type), GET /api/default/users/roles (roles offered)
  2. POST /api/default/users for each candidate role, with a 32-char password
     drawn from [A-Za-z0-9-_] (what a Terraform random_password with
     override_special="-_" yields); records status and body
  3. POSTs the same email again (duplicate) and records the answer
  4. PUT /api/default/users/{email} with a new password, then checks old
     password fails and new one works
  5. for each created user, POST one OTLP/HTTP JSON span (timestamped now) to
     /api/default/v1/traces with Basic auth; records status and rejectedSpans
Exits 0 only when a user whose stored role is below admin ingests with 200 and
no rejected spans, and the password update takes effect.
"""

import base64
import json
import os
import secrets
import string
import subprocess
import sys
import time
import urllib.error
import urllib.request

IMAGE = "openobserve/openobserve:v1.2.0"
NAME = "oo-spike-roles"
PORT = 15091
BASE = f"http://localhost:{PORT}"
ROOT = ("root@example.com", "Spike#Root123")
CANDIDATES = ["admin", "editor", "user", "viewer", "member", "service_account", "root"]
ALPHABET = string.ascii_letters + string.digits + "-_"


def tf_password(specials="-_"):
    """32 chars, upper/lower/digit, and at least one of `specials` (min_special=1)."""
    alphabet = string.ascii_letters + string.digits + specials
    while True:
        p = "".join(secrets.choice(alphabet) for _ in range(32))
        if (any(c.isupper() for c in p) and any(c.islower() for c in p)
                and any(c.isdigit() for c in p) and any(c in specials for c in p)):
            return p


def alnum_password():
    while True:
        p = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
        if any(c.isupper() for c in p) and any(c.islower() for c in p) and any(c.isdigit() for c in p):
            return p


def auth(user, pw):
    return "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()


def http(method, path, body=None, creds=ROOT):
    req = urllib.request.Request(BASE + path, method=method)
    if creds:
        req.add_header("Authorization", auth(*creds))
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def span_payload(tag):
    now = time.time_ns()
    return {"resourceSpans": [{
        "resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": f"spike-{tag}"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": [{
            "traceId": secrets.token_hex(16), "spanId": secrets.token_hex(8),
            "name": f"probe-{tag}", "kind": 1,
            "startTimeUnixNano": str(now - 1_000_000),
            "endTimeUnixNano": str(now), "status": {"code": 1},
        }]}],
    }]}


def start():
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    subprocess.run([
        "docker", "run", "-d", "--name", NAME, "-p", f"{PORT}:5080",
        "-e", f"ZO_ROOT_USER_EMAIL={ROOT[0]}",
        "-e", f"ZO_ROOT_USER_PASSWORD={ROOT[1]}",
        "-e", "ZO_DATA_DIR=/data", IMAGE,
    ], check=True, capture_output=True)
    for _ in range(60):
        try:
            if http("GET", "/healthz", creds=None)[0] == 200:
                return
        except Exception:
            pass
        time.sleep(1)
    sys.exit("openobserve did not come up")


def main():
    start()
    try:
        run()
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)


def run():
    s, b = http("GET", "/config", creds=None)
    print("GET /config", s, "build_type=", json.loads(b).get("build_type"),
          "version=", json.loads(b).get("version"))
    s, b = http("GET", "/api/default/users/roles")
    print("GET /api/default/users/roles", s, b[:500])

    for i, (label, pw) in enumerate([("alnum only", alnum_password()),
                                     ("only '-'", tf_password("-")),
                                     ("only '_'", tf_password("_"))]):
        email = f"pw-rule-{i}@example.com"
        s, b = http("POST", "/api/default/users", {"email": email, "password": pw,
                    "role": "admin", "first_name": "pw", "last_name": "pw"})
        print(f"password rule check ({label})", s, b[:200])

    created = {}
    for role in CANDIDATES:
        email = f"probe-{role}@example.com"
        pw = tf_password()
        body = {"email": email, "password": pw, "role": role,
                "first_name": "probe", "last_name": role}
        s, b = http("POST", "/api/default/users", body)
        print(f"POST /api/default/users role={role}", s, b[:300])
        if s == 200:
            created[role] = (email, pw)

    s, b = http("GET", "/api/default/users")
    try:
        listed = {u["email"]: u.get("role") for u in json.loads(b)["data"]}
    except Exception:
        listed = b[:500]
    print("GET /api/default/users", s, "roles as stored:", listed)

    pick = next(iter(created.values()), None)
    if pick:
        s, b = http("POST", "/api/default/users",
                    {"email": pick[0], "password": tf_password(), "role": "admin",
                     "first_name": "dup", "last_name": "dup"})
        print("POST duplicate", pick[0], s, b[:300])

    ingest = {}
    for role, creds in created.items():
        s, b = http("POST", "/api/default/v1/traces", span_payload(role), creds)
        print(f"OTLP POST /api/default/v1/traces as role={role}", s, b[:300])
        ingest[role] = (s, b)
    s, b = http("POST", "/api/default/v1/traces", span_payload("anon"), None)
    print("OTLP POST no auth", s, b[:200])
    s, b = http("POST", "/api/default/v1/traces", span_payload("bad"),
                ("probe-nobody@example.com", "wrong"))
    print("OTLP POST unknown user", s, b[:200])

    def ok(sb):
        s, b = sb
        if s != 200:
            return False
        try:
            ps = json.loads(b).get("partialSuccess") or {}
        except Exception:
            return True
        return int(ps.get("rejectedSpans", 0) or 0) == 0

    for role, creds in created.items():
        s, b = http("POST", "/api/default/users", {"email": f"made-by-{role}@example.com",
                    "password": tf_password(), "role": "admin",
                    "first_name": "x", "last_name": "x"}, creds)
        print(f"role={role} creating a user (admin power?)", s, b[:200])
        s, b = http("GET", "/api/default/users", creds=creds)
        print(f"role={role} listing users", s, b[:120])

    stored = listed if isinstance(listed, dict) else {}
    lesser = [r for r in created
              if stored.get(created[r][0]) not in ("root", "admin") and ok(ingest[r])]
    print("ingest ok by role as requested:", [r for r in created if ok(ingest[r])])
    refused = [r for r in created if not ok(ingest[r])]
    print("ingest ok with a stored role below admin:", lesser)
    print("ingest refused:", refused)

    rotated = False
    target = "service_account" if "service_account" in created else next(iter(created), None)
    if target:
        email, old = created[target]
        new = tf_password()
        bodies = [
            {"change_password": True, "new_password": new},
            {"change_password": True, "new_password": new, "role": target,
             "first_name": "probe", "last_name": target},
        ]
        for body in bodies:
            s, b = http("PUT", f"/api/default/users/{email}", body)
            print("PUT /api/default/users/{email} body keys", sorted(body), s, b[:300])
            so, _ = http("POST", "/api/default/v1/traces", span_payload("old"), (email, old))
            sn, bn = http("POST", "/api/default/v1/traces", span_payload("new"), (email, new))
            print("  after PUT: old password ingest", so, "new password ingest", sn, bn[:150])
            if so != 200 and ok((sn, bn)):
                rotated = True
                break

    s, b = http("POST", "/api/default/_search?type=traces", {"query": {
        "sql": 'SELECT service_name, COUNT(*) AS n FROM "default" GROUP BY service_name',
        "start_time": (time.time_ns() // 1000) - 3_600_000_000,
        "end_time": (time.time_ns() // 1000) + 60_000_000}})
    print("search traces by service_name", s, b[:600])

    print("RESULT lesser_ingest=", lesser, "rotated=", rotated)
    sys.exit(0 if lesser and rotated else 1)


if __name__ == "__main__":
    main()
