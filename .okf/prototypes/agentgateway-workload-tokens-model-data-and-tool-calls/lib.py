import base64, json, time, urllib.error, urllib.request
GW, SIDE, OO, UP, V = "http://localhost:34000", "http://localhost:34100", "http://localhost:35080", "http://localhost:39001", "http://localhost:38200"
def http(m, u, b=None, h={}, t=60):
    q = urllib.request.Request(u, b if isinstance(b, bytes) else json.dumps(b).encode() if b is not None else None, {"content-type": "application/json", **h}, method=m)
    try:
        r = urllib.request.urlopen(q, timeout=t); return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
    except Exception as e: return 0, repr(e).encode()
def J(b):
    try: return json.loads(b)
    except Exception: return {}
def bear(x): return {"authorization": "Bearer " + x}
def vault(m, p, b=None, ok=True):
    s, r = http(m, V + "/v1/" + p, b, {"x-vault-token": "root"})
    if ok and s >= 300: raise SystemExit(f"vault {p} {s} {r}")
    return J(r).get("data")
def token(role): return vault("GET", "identity/oidc/token/" + role)["token"]
def login(name): return J(http("POST", V + f"/v1/auth/userpass/login/{name}", {"password": "x"})[1])["auth"]["client_token"]
def mint(role, as_): return J(http("GET", V + f"/v1/identity/oidc/token/{role}", None, {"x-vault-token": login(as_)})[1])["data"]["token"]
def chat(m, **k): return {"model": m, "messages": [{"role": "user", "content": "hi"}], **k}
