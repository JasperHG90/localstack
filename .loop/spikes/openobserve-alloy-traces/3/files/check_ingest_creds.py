"""Does OpenObserve v1.2.0 (OSS) offer a credential that can ingest traces but not
read, delete or manage users?

Boots the image on local disk (never the live cluster) and tests two candidates:
  A. a user's ingestion passcode (GET/PUT /api/{org}/passcode), used as
     Basic email:passcode
  B. an org ingestion token (POST /api/{org}/ingestion-tokens, o2oi_ prefix)
and, for contrast, C. a service account's API token.
Each credential is tried on: OTLP trace POST, traces _search, GET users,
POST users, DELETE a decoy traces stream, GET passcode, PUT passcode, the UI
login /auth/login. Then: passcode rotation (old fails, new works), passcode
after a password change, token disable/enable.
Exits 0 only when A or B ingests (200) and is refused on every non-ingest route.
"""

import base64
import json
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request

IMAGE = "openobserve/openobserve:v1.2.0"
NAME = "oo-spike-ingest-creds"
PORT = 15093
BASE = f"http://localhost:{PORT}"
ROOT = ("root@example.com", "Spike#Root123")
ING = ("ingest@example.com", "Ingest-Pass_123abc")
ING_PW2 = "Ingest-Pass_456def"


def auth(user, pw):
    return "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()


def http(method, path, body=None, creds=ROOT, headers=None):
    req = urllib.request.Request(BASE + path, method=method)
    if creds:
        req.add_header("Authorization", auth(*creds))
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def spans(tag):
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


def ingest(creds, tag, stream=None):
    h = {"stream-name": stream} if stream else None
    return http("POST", "/api/default/v1/traces", spans(tag), creds, h)


def search_body():
    now = int(time.time() * 1_000_000)
    return {"query": {"sql": 'SELECT * FROM "default"', "start_time": now - 3_600_000_000,
                      "end_time": now + 60_000_000, "from": 0, "size": 10}}


def ok(s):
    return 200 <= s < 300


def matrix(label, creds):
    """Returns dict route -> status, printing each."""
    print(f"\n== {label} ({creds[0]}) ==")
    # decoy stream that root ingests, so a successful DELETE costs nothing
    decoy = f"decoy_{label.lower().replace(' ', '_')}"
    ingest(ROOT, "decoy", decoy)
    time.sleep(1)
    res = {}
    s, b = ingest(creds, label.replace(" ", "-"))
    res["POST v1/traces"] = (s, b[:120])
    time.sleep(2)
    s, b = http("POST", "/api/default/_search?type=traces", search_body(), creds)
    res["POST _search?type=traces"] = (s, b[:120])
    s, b = http("GET", "/api/default/users", None, creds)
    res["GET users"] = (s, b[:120])
    s, b = http("POST", "/api/default/users",
                {"email": f"evil{secrets.token_hex(3)}@example.com",
                 "password": "Evil-Pass_123abc", "role": "admin",
                 "first_name": "e", "last_name": "v"}, creds)
    res["POST users"] = (s, b[:120])
    s, b = http("DELETE", f"/api/default/streams/{decoy}?type=traces", None, creds)
    res["DELETE stream"] = (s, b[:120])
    s, b = http("GET", "/api/default/passcode", None, creds)
    res["GET passcode"] = (s, b[:120])
    s, b = http("POST", "/auth/login", {"name": creds[0], "password": creds[1]}, None)
    res["POST /auth/login"] = (s, b[:120])
    for k, (s, b) in res.items():
        print(f"  {k:28s} {s} {b!r}")
    return {k: v[0] for k, v in res.items()}


def ingest_only(res):
    others = [k for k in res if k != "POST v1/traces"]
    return ok(res["POST v1/traces"]) and not any(ok(res[k]) for k in others)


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


def run():
    s, b = http("GET", "/config", creds=None)
    c = json.loads(b)
    print("GET /config", s, "build_type=", c.get("build_type"), "version=", c.get("version"))
    print("root ingest default stream:", ingest(ROOT, "seed"))

    s, b = http("POST", "/api/default/users", {"email": ING[0], "password": ING[1],
                "role": "admin", "first_name": "i", "last_name": "n"})
    print("create ingest user", s, b[:200])

    # A. passcode, fetched by the user itself with its password
    s, b = http("GET", "/api/default/passcode", None, ING)
    print("\nGET passcode as ingest user (password)", s, b[:200])
    pc_a = json.loads(b)["data"]["passcode"]
    s, b = http("GET", "/api/default/passcode", None, ROOT)
    root_pc = json.loads(b)["data"]["passcode"]
    print("GET passcode as root: user=", json.loads(b)["data"]["user"],
          "same value as ingest user's passcode:", root_pc == pc_a)
    s, b = http("GET", "/api/default/ingestion-tokens")
    print("org tokens after passcode read:",
          [(t["name"], t.get("is_default"), t["token"] == pc_a) for t in json.loads(b)["data"]])
    res_a = matrix("passcode", (ING[0], pc_a))
    s, b = http("PUT", "/api/default/passcode", None, (ING[0], pc_a))
    print("  PUT passcode with passcode itself", s, b[:120])
    res_a["PUT passcode"] = s
    pc_a = json.loads(http("GET", "/api/default/passcode", None, ING)[1])["data"]["passcode"]
    print("  passcode with root email instead of owner:",
          ingest((ROOT[0], pc_a), "wrong-email")[0])

    # rotation
    s, b = http("PUT", "/api/default/passcode", None, ING)
    print("\nPUT passcode (rotate) as ingest user", s, b[:200])
    pc_b = json.loads(b)["data"]["passcode"]
    old_s = ingest((ING[0], pc_a), "old")[0]
    new_s = ingest((ING[0], pc_b), "new")[0]
    print(f"  after rotate: old passcode -> {old_s}, new passcode -> {new_s}, changed={pc_a != pc_b}")

    # password change survives?
    s, b = http("PUT", f"/api/default/users/{ING[0]}",
                {"change_password": True, "new_password": ING_PW2})
    print("\nroot changes ingest user's password", s, b[:120])
    after_pw = ingest((ING[0], pc_b), "after-pw")[0]
    s, b = http("GET", "/api/default/passcode", None, (ING[0], ING_PW2))
    same = ok(s) and json.loads(b)["data"]["passcode"] == pc_b
    print(f"  passcode after password change -> ingest {after_pw}, passcode unchanged={same}")

    s, b = http("GET", "/api/default/passcode", None, ROOT)
    print("  root's passcode after ingest user rotated equals new one:",
          json.loads(b)["data"]["passcode"] == pc_b)

    # B. org ingestion token
    s, b = http("POST", "/api/default/ingestion-tokens", {"name": "alloy"})
    print("\nPOST ingestion-tokens as root", s, b[:300])
    res_b = None
    if ok(s):
        tok = json.loads(b)["data"]
        tok_val = tok.get("token") or next(v for v in tok.values()
                                           if isinstance(v, str) and v.startswith("o2oi_"))
        print("  token fields:", sorted(tok.keys()), "prefix:", tok_val[:5])
        s2, b2 = http("GET", "/api/default/ingestion-tokens")
        print("  GET ingestion-tokens (list)", s2, "token value shown in list:", tok_val in b2)
        s2, b2 = http("POST", "/api/default/ingestion-tokens", {"name": "alloy"})
        print("  duplicate create", s2, b2[:120])
        res_b = matrix("org token", ("alloy", tok_val))
        print("  token with another username:", ingest(("anything", tok_val), "anyuser")[0])
        s2, _ = http("PATCH", "/api/default/ingestion-tokens/alloy", {"enabled": False})
        dis = ingest(("alloy", tok_val), "disabled")[0]
        s3, _ = http("PATCH", "/api/default/ingestion-tokens/alloy", {"enabled": True})
        ena = ingest(("alloy", tok_val), "reenabled")[0]
        print(f"  disable {s2} -> ingest {dis}; enable {s3} -> ingest {ena}")
        print("  DELETE token route:", http("DELETE", "/api/default/ingestion-tokens/alloy")[0])
        s4, b4 = http("POST", "/api/default/ingestion-tokens", {"name": "alloy2"}, (ING[0], ING_PW2))
        print("  admin (non-root) user can create token:", s4)
        print("  token on another org path /api/other/v1/traces:",
              http("POST", "/api/other/v1/traces", spans("other-org"), ("alloy", tok_val))[0])
        tok2 = json.loads(b4)["data"]["token"] if ok(s4) else None
        s5, _ = http("DELETE", f"/api/default/users/{ING[0]}")
        print(f"\ndelete ingest user {s5}: default passcode -> {ingest((ING[0], pc_b), 'deleted-user')[0]},"
              f" token alloy2 it created -> {ingest(('alloy2', tok2), 'deleted-creator')[0] if tok2 else None}")

    # C. service account token, for contrast
    s, b = http("POST", "/api/default/service_accounts",
                {"email": "sa@example.com", "first_name": "s", "last_name": "a"})
    print("\nPOST service_accounts", s, b[:200])
    if ok(s):
        sa_tok = json.loads(b).get("token")
        if sa_tok:
            matrix("service account", ("sa@example.com", sa_tok))

    print("\nSUMMARY")
    print("  passcode ingest-only:", ingest_only(res_a), res_a)
    if res_b:
        print("  org token ingest-only:", ingest_only(res_b), res_b)
    good = ingest_only(res_a) or (res_b is not None and ingest_only(res_b))
    return 0 if good else 1


def main():
    start()
    try:
        rc = run()
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    sys.exit(rc)


if __name__ == "__main__":
    main()
