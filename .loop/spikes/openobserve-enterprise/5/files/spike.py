"""Spike: can OpenObserve Enterprise v1.2.0 sign a user in through Vault's
identity OIDC provider, set up like the `lab` provider in
deployments/infrastructure/oidc.tf, and does it need Dex in between?

Local docker only: a dev Vault, the Enterprise image, and (mode `dex`) Dex.
Modes:
  direct  OpenObserve's O2_DEX_* settings point straight at Vault.
  swap    as direct, but a host proxy posing as `vault` returns the id_token
          in place of Vault's opaque access_token. Diagnostic only.
  dex     Dex sits between: OpenObserve -> Dex (oidc connector) -> Vault.
Exits 0 only when a userpass login ends in an OpenObserve session and the
Vault user exists in OpenObserve. KEEP=1 leaves the containers running;
O2_EXTRA="K=V;K=V" adds OpenObserve env.
"""

import base64
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

IMAGE = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
DEX_IMAGE = "ghcr.io/dexidp/dex:v2.44.0"
NET = "spike-oidc"
VPORT, OPORT, DPORT = 18200, 15080, 15556
V, O, D = f"http://localhost:{VPORT}", f"http://localhost:{OPORT}", f"http://localhost:{DPORT}"
ISSUER = "http://vault:8200/v1/identity/oidc/provider/lab"
DEX_ISSUER = "http://dex:5556/dex"
O2_REDIRECT = f"{O}/config/redirect"
MODE = sys.argv[1] if len(sys.argv) > 1 else "direct"
EXTRA_ENV = [e for e in os.environ.get("O2_EXTRA", "").split(";") if e]
DEX_SECRET = "dex-static-client-secret"
CONTAINERS = ("spk-vault", "spk-o2", "spk-dex")


def sh(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True)


def http(method, url, body=None, headers=None, opener=None, raw=False):
    data = None
    h = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        resp = (opener or urllib.request.build_opener()).open(req, timeout=30)
        code, rh, txt = resp.status, resp.headers, resp.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        code, rh, txt = e.code, e.headers, e.read().decode(errors="replace")
    if raw:
        return code, rh, txt
    try:
        return code, json.loads(txt) if txt else None
    except json.JSONDecodeError:
        return code, txt


def vault(method, path, body=None):
    code, out = http(method, f"{V}/v1/{path}", body, {"X-Vault-Token": "root"})
    if code >= 300:
        sys.exit(f"vault {method} {path} -> {code} {out}")
    return out


def wait(url, what, container):
    for _ in range(90):
        try:
            if http("GET", url)[0] == 200:
                return
        except Exception:
            pass
        time.sleep(1)
    print(sh("docker", "logs", container, check=False).stderr[-3000:])
    sys.exit(f"{what} did not start")


def start_vault():
    sh("docker", "network", "create", NET, check=False)
    sh("docker", "rm", "-f", *CONTAINERS, check=False)
    sh("docker", "run", "-d", "--name", "spk-vault", "--network", NET,
       "--network-alias", "vault", "-p", f"{VPORT}:8200",
       "-e", "VAULT_DEV_ROOT_TOKEN_ID=root",
       "-e", "VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200", "hashicorp/vault:1.18")
    wait(f"{V}/v1/sys/health", "vault", "spk-vault")


def setup_vault(redirect_uri):
    """Mirror oidc.tf: key `lab`, scopes groups+email, provider `lab`, an
    assignment on a group, a confidential client; userpass user -> entity in
    group `developer`."""
    vault("POST", "sys/auth/userpass", {"type": "userpass"})
    accessor = vault("GET", "sys/auth")["data"]["userpass/"]["accessor"]
    vault("POST", "auth/userpass/users/jasper", {"password": "pw"})
    ent = vault("POST", "identity/entity", {
        "name": "operator", "metadata": {"email": "jasper@example.com"}})["data"]["id"]
    vault("POST", "identity/entity-alias", {
        "name": "jasper", "canonical_id": ent, "mount_accessor": accessor})
    grp = vault("POST", "identity/group", {
        "name": "developer", "type": "internal", "member_entity_ids": [ent]})["data"]["id"]
    key = {"algorithm": "RS256", "rotation_period": 86400, "verification_ttl": 86400}
    vault("POST", "identity/oidc/key/lab", key)
    vault("POST", "identity/oidc/scope/groups", {
        "template": '{"groups":{{identity.entity.groups.names}}}'})
    vault("POST", "identity/oidc/scope/email", {
        "template": '{"email":{{identity.entity.metadata.email}}}'})
    vault("POST", "identity/oidc/assignment/openobserve", {"group_ids": [grp], "entity_ids": []})
    vault("POST", "identity/oidc/client/openobserve", {
        "key": "lab", "redirect_uris": [redirect_uri], "assignments": ["openobserve"],
        "client_type": "confidential", "id_token_ttl": 3600, "access_token_ttl": 3600})
    c = vault("GET", "identity/oidc/client/openobserve")["data"]
    vault("POST", "identity/oidc/key/lab", {**key, "allowed_client_ids": [c["client_id"]]})
    vault("POST", "identity/oidc/provider/lab", {
        "issuer": "http://vault:8200", "allowed_client_ids": [c["client_id"]],
        "scopes_supported": ["groups", "email"]})
    disc = http("GET", f"{V}/v1/identity/oidc/provider/lab/.well-known/openid-configuration")[1]
    print("vault discovery:", {k: disc[k] for k in (
        "issuer", "authorization_endpoint", "token_endpoint", "jwks_uri")})
    return c["client_id"], c["client_secret"]


def start_swap_proxy():
    """Diagnostic: serve the host's :8200 as `vault`, forward to the real
    Vault, and return the id_token in place of the opaque access_token."""
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def _fwd(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else None
            hdr = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "content-length")}
            req = urllib.request.Request(V + self.path, data=body, headers=hdr, method=self.command)
            try:
                r = urllib.request.urlopen(req, timeout=30)
                code, rh, data = r.status, r.headers, r.read()
            except urllib.error.HTTPError as e:
                code, rh, data = e.code, e.headers, e.read()
            if self.path.endswith("/token") and code == 200:
                j = json.loads(data)
                j["access_token"] = j["id_token"]
                data = json.dumps(j).encode()
                print("  proxy: swapped access_token for id_token")
            self.send_response(code)
            self.send_header("Content-Type", rh.get("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _fwd

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("0.0.0.0", 8200), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def start_dex(vault_client_id, vault_secret):
    cfg = {
        "issuer": DEX_ISSUER,
        "storage": {"type": "memory"},
        "web": {"http": "0.0.0.0:5556"},
        "oauth2": {"skipApprovalScreen": True},
        "enablePasswordDB": False,
        "staticClients": [{
            "id": "openobserve", "name": "OpenObserve", "secret": DEX_SECRET,
            "redirectURIs": [O2_REDIRECT]}],
        "connectors": [{
            "type": "oidc", "id": "vault", "name": "Vault",
            "config": {
                "issuer": ISSUER,
                "clientID": vault_client_id,
                "clientSecret": vault_secret,
                "redirectURI": f"{DEX_ISSUER}/callback",
                "scopes": ["openid", "email", "groups"],
                "insecureSkipEmailVerified": True,
                "insecureEnableGroups": True,
                "userNameKey": "email",
            }}],
    }
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "config.json"), "w") as f:
        json.dump(cfg, f)
    os.chmod(d, 0o755)
    os.chmod(os.path.join(d, "config.json"), 0o644)
    shown = json.loads(json.dumps(cfg))
    shown["staticClients"][0]["secret"] = "<redacted>"
    shown["connectors"][0]["config"]["clientSecret"] = "<redacted>"
    print("dex config:", json.dumps(shown))
    sh("docker", "run", "-d", "--name", "spk-dex", "--network", NET,
       "--network-alias", "dex", "-p", f"{DPORT}:5556", "-v", f"{d}:/cfg:ro",
       DEX_IMAGE, "dex", "serve", "/cfg/config.json")
    wait(f"{D}/dex/.well-known/openid-configuration", "dex", "spk-dex")


def start_o2(client_id, secret):
    if MODE == "dex":
        sso = {
            "O2_DEX_BASE_URL": DEX_ISSUER,
            "O2_DEX_CLIENT_ID": "openobserve",
            "O2_DEX_CLIENT_SECRET": DEX_SECRET,
            "O2_DEX_SCOPES": "openid profile email groups offline_access",
        }
    else:
        # BASE_URL must be the issuer: OpenObserve reads
        # BASE_URL/.well-known/openid-configuration. The browser URL is
        # BASE_URL + AUTH suffix joined as strings; the dot segments climb out
        # of /v1/identity/oidc/provider/lab to Vault's UI authorize page, the
        # one a browser can sign in on (the /v1 one answers 403 without a token).
        sso = {
            "O2_DEX_BASE_URL": ISSUER,
            "O2_DEX_AUTH_EP_SUFFIX": "/../../../../../ui/vault/identity/oidc/provider/lab/authorize",
            "O2_DEX_TOKEN_EP_SUFFIX": "/token",
            "O2_DEX_KEYS_EP_SUFFIX": "/.well-known/keys",
            "O2_DEX_CLIENT_ID": client_id,
            "O2_DEX_CLIENT_SECRET": secret,
            "O2_DEX_SCOPES": "openid email groups",
        }
    env = {
        "ZO_ROOT_USER_EMAIL": "root@example.com",
        "ZO_ROOT_USER_PASSWORD": "Complexpass#123",
        "ZO_DATA_DIR": "/data/",
        "ZO_WEB_URL": O,
        "ZO_TELEMETRY": "false",
        "O2_DEX_ENABLED": "true",
        "O2_DEX_REDIRECT_URL": O2_REDIRECT,
        "O2_CALLBACK_URL": f"{O}/web/cb",
        "O2_DEX_GROUP_CLAIM": "groups",
        "O2_DEX_DEFAULT_ORG": "default",
        "O2_DEX_DEFAULT_ROLE": "viewer",
        # Off (the default), each `groups` value names an ORG: the user lands
        # in org `developer`, and the first sign-in fails on a foreign key
        # because that org does not exist yet. On, groups name custom roles
        # in O2_DEX_DEFAULT_ORG and the user gets O2_DEX_DEFAULT_ROLE there.
        "O2_MAP_GROUP_TO_ROLE": "true",
        "O2_DEX_NATIVE_LOGIN_ENABLED": "true",
        **sso,
    }
    for kv in EXTRA_ENV:
        k, _, v = kv.partition("=")
        env[k] = v
    print("o2 env:")
    for k, v in sorted(env.items()):
        print(f"  {k}={'<redacted>' if 'SECRET' in k or 'PASSWORD' in k else v}")
    args = ["docker", "run", "-d", "--name", "spk-o2", "--network", NET, "-p", f"{OPORT}:5080"]
    if MODE == "swap":
        args += ["--add-host", "vault:host-gateway"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, IMAGE)
    wait(f"{O}/healthz", "openobserve", "spk-o2")


def to_host(u):
    return u.replace("http://vault:8200", V).replace("http://dex:5556", D)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def jwt_claims(tok):
    p = tok.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))


def browse(url, op, stop):
    """Follow redirects like a browser until `stop(url)` is true."""
    for _ in range(10):
        u = urllib.parse.urlsplit(to_host(url))
        u = u._replace(path=posixpath.normpath(u.path))
        url = urllib.parse.urlunsplit(u)
        if stop(url):
            return url
        code, rh, txt = http("GET", url.replace(" ", "%20"), opener=op, raw=True)
        loc = rh.get("Location") if rh else None
        print(f"  GET {u.netloc}{u.path} -> {code} {('-> ' + loc[:110]) if loc else txt[:200]!r}")
        if not loc:
            return None
        url = urllib.parse.urljoin(url, loc)
    return None


def o2_logs(pattern):
    logs = sh("docker", "logs", "spk-o2", check=False)
    return "\n".join(l[33:] for l in (logs.stdout + logs.stderr).splitlines()
                     if re.search(pattern, l))[-3500:]


def flow():
    jar = CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)
    cfg = http("GET", f"{O}/config", opener=op)[1]
    print("GET /config:", {k: cfg.get(k) for k in ("build_type", "sso_enabled", "native_login_enabled")})
    code, start = http("GET", f"{O}/config/dex_login", opener=op)
    print("GET /config/dex_login:", code, start)
    vault_page = browse(start, op, lambda u: "/ui/vault/identity/oidc/provider/lab/authorize" in u)
    if not vault_page:
        return False, "never reached Vault's authorize page"
    u = urllib.parse.urlsplit(vault_page)
    q = dict(urllib.parse.parse_qsl(u.query))
    print("browser reaches Vault UI authorize page:", http("GET", f"{V}{u.path}", raw=True)[0],
          "params:", sorted(q))
    print("same request on the /v1 API path without a Vault token:",
          http("GET", f"{V}{u.path.replace('/ui/vault/', '/v1/')}?{urllib.parse.urlencode(q)}"))
    # The Vault UI signs the user in with userpass, then calls the /v1
    # authorize endpoint with that token. Do the same.
    tok = http("POST", f"{V}/v1/auth/userpass/login/jasper", {"password": "pw"})[1]["auth"]["client_token"]
    code, out = http("GET", f"{V}{u.path.replace('/ui/vault/', '/v1/')}?{urllib.parse.urlencode(q)}",
                     headers={"X-Vault-Token": tok})
    print("vault authorize with user token:", code, sorted(out) if code == 200 else out)
    if code != 200:
        return False, f"vault authorize refused: {code} {out}"
    back = q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": out["code"], "state": out["state"]})
    o2_cb = browse(back, op, lambda x: x.startswith(O2_REDIRECT))
    if not o2_cb:
        return False, "never got back to OpenObserve's /config/redirect"
    code, rh, txt = http("GET", o2_cb, opener=op, raw=True)
    loc = (rh.get("Location") if rh else None) or ""
    print("GET OpenObserve /config/redirect:", code, "Location:", loc[:90], "body:", txt[:200])
    print("cookies:", sorted(c.name for c in jar))
    print("o2 log lines:\n" + o2_logs(r"o2_dex|auth::jwt|db::user|session|status: Redirect|/config/redirect"))
    if code != 302 or "/web/cb" not in loc:
        return False, f"OpenObserve refused the callback: {code} {txt[:80]}"
    frag = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(loc).fragment))
    if "id_token" in frag:
        print("OpenObserve id_token claims:", jwt_claims(frag["id_token"]))
    auth = "Basic " + base64.b64encode(b"root@example.com:Complexpass#123").decode()
    orgs = [o["identifier"] for o in http("GET", f"{O}/api/organizations", headers={"Authorization": auth})[1]["data"]]
    print("organizations:", orgs)
    me = []
    for org in orgs:
        for x in http("GET", f"{O}/api/{org}/users", headers={"Authorization": auth})[1].get("data", []):
            if x.get("email") == "jasper@example.com":
                me.append({"org": org, "role": x.get("role"), "is_external": x.get("is_external")})
    print("Vault user in OpenObserve:", me)
    org = me[0]["org"] if me else "default"
    code2, body2 = http("GET", f"{O}/api/{org}/streams", opener=op)
    print(f"GET /api/{org}/streams with the session cookie:", code2, str(body2)[:160])
    for p in ("roles", "groups"):
        print(f"GET /api/default/{p} (custom roles; need OpenFGA):",
              http("GET", f"{O}/api/default/{p}", headers={"Authorization": auth}))
    return bool(me) and code2 == 200, f"user={me[0] if me else None}, session_api={code2}"


def main():
    start_vault()
    redirect = f"{DEX_ISSUER}/callback" if MODE == "dex" else O2_REDIRECT
    cid, secret = setup_vault(redirect)
    if MODE == "dex":
        start_dex(cid, secret)
    if MODE == "swap":
        start_swap_proxy()
    start_o2(cid, secret)
    try:
        ok, why = flow()
    finally:
        if not os.environ.get("KEEP"):
            sh("docker", "rm", "-f", *CONTAINERS, check=False)
    print(f"RESULT mode={MODE}:", "PASS" if ok else "FAIL", why)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
