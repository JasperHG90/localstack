"""Spike: does Dex v2.44.0 (arm64) run on Postgres storage with an https
issuer while listening on plain http behind a TLS-terminating proxy, keep its
signing keys across a restart, and serve OpenObserve Enterprise v1.2.0's
server-side discovery, token and JWKS calls through that public https URL?

Local docker only, invented data. Containers: postgres 16, dev Vault 1.18 set
up like oidc.tf's `lab` provider, Dex on Postgres, haproxy terminating TLS for
https://dex.test and https://o2.test with a CA made here, OpenObserve
Enterprise trusting that CA.

Phases:
  1 sign-in through the proxy
  2 restart Dex: same kid in JWKS and `keys` table, sign-in again (O2 not restarted)
  3 force a rotation (keys.next_rotation in the past): new kid, sign-in again
Exits 0 when phases 1 and 2 pass. Phases 3 and 4 are reported, not gated.
  4 natural rotation: next_rotation due in 75s, O2 fetched fresh, sign-in after rotation
KEEP=1 leaves containers running.
"""

import base64
import json
import os
import posixpath
import re
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

O2_IMAGE = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
DEX_IMAGE = "ghcr.io/dexidp/dex:v2.44.0"
NET = "spkdp-net"
P = "spkdp-"
CONTAINERS = [P + n for n in ("pg", "vault", "dex", "proxy", "o2")]
VPORT, HPORT, DPORT_PLAIN, OPORT_PLAIN = 18210, 18443, 18556, 18080
V = f"http://localhost:{VPORT}"
DEX_ISSUER = "https://dex.test/dex"
O2_URL = "https://o2.test"
O2_REDIRECT = f"{O2_URL}/config/redirect"
VAULT_ISSUER = "http://vault:8200/v1/identity/oidc/provider/lab"
DEX_SECRET = "dex-static-client-secret"
WORK = tempfile.mkdtemp(prefix="spkdp-")
os.chmod(WORK, 0o755)
CA = os.path.join(WORK, "ca.crt")
RESULTS = {}


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"{' '.join(args[:4])} failed: {r.stderr[-2000:]}")
    return r


def host_ctx():
    c = ssl.create_default_context(cafile=CA)
    c.check_hostname = False  # host reaches the proxy as localhost; routing is by Host header
    return c


def to_host(url):
    """Map an in-cluster URL to what the host can reach, plus a Host header."""
    u = urllib.parse.urlsplit(url)
    if u.scheme == "https" and u.hostname in ("dex.test", "o2.test"):
        return urllib.parse.urlunsplit(u._replace(netloc=f"localhost:{HPORT}")), u.hostname
    if u.hostname == "vault":
        return urllib.parse.urlunsplit(u._replace(netloc=f"localhost:{VPORT}")), None
    return url, None


def http(method, url, body=None, headers=None, opener=None, raw=False):
    url, host = to_host(url)
    data = None
    h = dict(headers or {})
    if host:
        h["Host"] = host
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    op = opener or urllib.request.build_opener(urllib.request.HTTPSHandler(context=host_ctx()))
    try:
        resp = op.open(req, timeout=30)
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


def wait(url, what, container, tries=90):
    for _ in range(tries):
        try:
            if http("GET", url)[0] == 200:
                return
        except Exception:
            pass
        time.sleep(1)
    print(sh("docker", "logs", container, check=False).stderr[-3000:])
    sys.exit(f"{what} did not start")


def make_certs():
    def ossl(*a):
        sh("openssl", *a)
    ossl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=spike-ca",
         "-keyout", f"{WORK}/ca.key", "-out", CA)
    ossl("req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=dex.test",
         "-keyout", f"{WORK}/srv.key", "-out", f"{WORK}/srv.csr")
    with open(f"{WORK}/ext.cnf", "w") as f:
        f.write("subjectAltName=DNS:dex.test,DNS:o2.test\n")
    ossl("x509", "-req", "-in", f"{WORK}/srv.csr", "-CA", CA, "-CAkey", f"{WORK}/ca.key",
         "-CAcreateserial", "-days", "2", "-extfile", f"{WORK}/ext.cnf", "-out", f"{WORK}/srv.crt")
    with open(f"{WORK}/proxy.pem", "w") as out:
        for n in ("srv.crt", "srv.key"):
            out.write(open(f"{WORK}/{n}").read())
    for n in ("ca.crt", "proxy.pem"):
        os.chmod(f"{WORK}/{n}", 0o644)


def start_base():
    sh("docker", "rm", "-f", *CONTAINERS, check=False)
    sh("docker", "network", "create", NET, check=False)
    sh("docker", "run", "-d", "--name", P + "pg", "--network", NET, "--network-alias", "pg",
       "-e", "POSTGRES_USER=dex", "-e", "POSTGRES_PASSWORD=dexpw", "-e", "POSTGRES_DB=dex",
       "postgres:16-alpine")
    sh("docker", "run", "-d", "--name", P + "vault", "--network", NET,
       "--network-alias", "vault", "-p", f"{VPORT}:8200",
       "-e", "VAULT_DEV_ROOT_TOKEN_ID=root",
       "-e", "VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200", "hashicorp/vault:1.18")
    wait(f"{V}/v1/sys/health", "vault", P + "vault")
    for _ in range(60):
        if sh("docker", "exec", P + "pg", "pg_isready", "-U", "dex", check=False).returncode == 0:
            break
        time.sleep(1)


def setup_vault():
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
    vault("POST", "identity/oidc/assignment/dex", {"group_ids": [grp], "entity_ids": []})
    vault("POST", "identity/oidc/client/dex", {
        "key": "lab", "redirect_uris": [f"{DEX_ISSUER}/callback"], "assignments": ["dex"],
        "client_type": "confidential", "id_token_ttl": 3600, "access_token_ttl": 3600})
    c = vault("GET", "identity/oidc/client/dex")["data"]
    vault("POST", "identity/oidc/key/lab", {**key, "allowed_client_ids": [c["client_id"]]})
    vault("POST", "identity/oidc/provider/lab", {
        "issuer": "http://vault:8200", "allowed_client_ids": [c["client_id"]],
        "scopes_supported": ["groups", "email"]})
    return c["client_id"], c["client_secret"]


def dex_config(vid, vsecret):
    return {
        "issuer": DEX_ISSUER,
        "storage": {"type": "postgres", "config": {
            "host": "pg", "port": 5432, "database": "dex", "user": "dex",
            "password": "dexpw", "ssl": {"mode": "disable"}}},
        "web": {"http": "0.0.0.0:5556"},
        "oauth2": {"skipApprovalScreen": True},
        "enablePasswordDB": False,
        "staticClients": [{
            "id": "openobserve", "name": "OpenObserve", "secret": DEX_SECRET,
            "redirectURIs": [O2_REDIRECT]}],
        "connectors": [{
            "type": "oidc", "id": "vault", "name": "Vault",
            "config": {
                "issuer": VAULT_ISSUER, "clientID": vid, "clientSecret": vsecret,
                "redirectURI": f"{DEX_ISSUER}/callback",
                "scopes": ["openid", "email", "groups"],
                "insecureSkipEmailVerified": True, "insecureEnableGroups": True,
                "userNameKey": "email"}}],
    }


def start_dex(vid, vsecret):
    cfg = dex_config(vid, vsecret)
    os.makedirs(f"{WORK}/dex", exist_ok=True)
    os.chmod(f"{WORK}/dex", 0o755)
    with open(f"{WORK}/dex/config.json", "w") as f:
        json.dump(cfg, f)
    os.chmod(f"{WORK}/dex/config.json", 0o644)
    shown = json.loads(json.dumps(cfg))
    shown["staticClients"][0]["secret"] = "<redacted>"
    shown["connectors"][0]["config"]["clientSecret"] = "<redacted>"
    shown["storage"]["config"]["password"] = "<redacted>"
    print("dex config:", json.dumps(shown))
    sh("docker", "run", "-d", "--name", P + "dex", "--network", NET, "--network-alias", "dex",
       "-p", f"{DPORT_PLAIN}:5556", "-v", f"{WORK}/dex:/cfg:ro",
       DEX_IMAGE, "dex", "serve", "/cfg/config.json")
    wait(f"http://localhost:{DPORT_PLAIN}/dex/.well-known/openid-configuration", "dex", P + "dex")


def start_proxy():
    cfg = f"""global
  log stdout format raw local0
resolvers docker
  nameserver dns 127.0.0.11:53
  hold valid 1s
defaults
  mode http
  default-server resolvers docker init-addr none
  log global
  option httplog
  timeout connect 5s
  timeout client 60s
  timeout server 60s
frontend https
  bind :443 ssl crt /p/proxy.pem
  http-request set-header X-Forwarded-Proto https
  use_backend dex if {{ hdr(host) -i dex.test }}
  default_backend o2
backend dex
  server dex dex:5556
backend o2
  server o2 o2:5080
"""
    with open(f"{WORK}/haproxy.cfg", "w") as f:
        f.write(cfg)
    os.chmod(f"{WORK}/haproxy.cfg", 0o644)
    sh("docker", "run", "-d", "--name", P + "proxy", "--network", NET,
       "--network-alias", "dex.test", "--network-alias", "o2.test", "-p", f"{HPORT}:443",
       "-v", f"{WORK}:/p:ro", "haproxy:3.0-alpine", "haproxy", "-f", "/p/haproxy.cfg")
    wait(f"{DEX_ISSUER}/.well-known/openid-configuration", "proxy->dex", P + "proxy")


def o2_trust_bundle():
    """System bundle from the O2 image plus the spike CA."""
    # The image is distroless (no shell, no cat): copy the file out instead.
    cid = sh("docker", "create", O2_IMAGE).stdout.strip()
    r = sh("docker", "cp", f"{cid}:/etc/ssl/certs/ca-certificates.crt", f"{WORK}/sys.crt", check=False)
    sh("docker", "rm", cid, check=False)
    base = open(f"{WORK}/sys.crt").read() if r.returncode == 0 else ""
    print("o2 image system bundle found:", r.returncode == 0, len(base), "bytes")
    path = f"{WORK}/o2-bundle.crt"
    with open(path, "w") as f:
        f.write(base + "\n" + open(CA).read())
    os.chmod(path, 0o644)
    return path


def start_o2():
    bundle = o2_trust_bundle()
    env = {
        "ZO_ROOT_USER_EMAIL": "root@example.com",
        "ZO_ROOT_USER_PASSWORD": "Complexpass#123",
        "ZO_DATA_DIR": "/data/",
        "ZO_WEB_URL": O2_URL,
        "ZO_TELEMETRY": "false",
        "O2_DEX_ENABLED": "true",
        "O2_DEX_BASE_URL": DEX_ISSUER,
        "O2_DEX_CLIENT_ID": "openobserve",
        "O2_DEX_CLIENT_SECRET": DEX_SECRET,
        "O2_DEX_SCOPES": "openid profile email groups offline_access",
        "O2_DEX_REDIRECT_URL": O2_REDIRECT,
        "O2_CALLBACK_URL": f"{O2_URL}/web/cb",
        "O2_DEX_GROUP_CLAIM": "groups",
        "O2_DEX_DEFAULT_ORG": "default",
        "O2_DEX_DEFAULT_ROLE": "viewer",
        "O2_MAP_GROUP_TO_ROLE": "true",
        "O2_DEX_NATIVE_LOGIN_ENABLED": "true",
        "SSL_CERT_FILE": "/etc/ssl/certs/ca-certificates.crt",
    }
    for kv in [e for e in os.environ.get("O2_EXTRA", "").split(";") if e]:
        k, _, v = kv.partition("=")
        env[k] = v
    print("o2 env:")
    for k, v in sorted(env.items()):
        print(f"  {k}={'<redacted>' if 'SECRET' in k or 'PASSWORD' in k else v}")
    print("o2 mount: CA bundle (image bundle + spike CA) -> /etc/ssl/certs/ca-certificates.crt:ro")
    args = ["docker", "run", "-d", "--name", P + "o2", "--network", NET, "--network-alias", "o2",
            "-p", f"{OPORT_PLAIN}:5080", "-v", f"{bundle}:/etc/ssl/certs/ca-certificates.crt:ro"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_IMAGE)
    wait(f"http://localhost:{OPORT_PLAIN}/healthz", "openobserve", P + "o2")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def browse(url, op, stop):
    for _ in range(10):
        u = urllib.parse.urlsplit(url)
        url = urllib.parse.urlunsplit(u._replace(path=posixpath.normpath(u.path)))
        if stop(url):
            return url
        code, rh, txt = http("GET", url.replace(" ", "%20"), opener=op, raw=True)
        loc = rh.get("Location") if rh else None
        print(f"  GET {u.scheme}://{u.netloc}{u.path} -> {code} {('-> ' + loc[:100]) if loc else txt[:200]!r}")
        if not loc:
            return None
        url = urllib.parse.urljoin(url, loc)
    return None


def o2_logs(pattern, since=None):
    args = ["docker", "logs", P + "o2"] + (["--since", since] if since else [])
    logs = sh(*args, check=False)
    return "\n".join(l[33:] for l in (logs.stdout + logs.stderr).splitlines()
                     if re.search(pattern, l))[-3000:]


def sign_in(label):
    """Fresh browser: OpenObserve -> Dex (https) -> Vault -> back. Returns ok."""
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 1))
    jar = CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect,
                                     urllib.request.HTTPSHandler(context=host_ctx()))
    print(f"--- sign-in {label}")
    code, start = http("GET", f"{O2_URL}/config/dex_login", opener=op)
    print("GET https://o2.test/config/dex_login:", code, str(start)[:120])
    if code != 200 or not str(start).startswith(DEX_ISSUER):
        return False
    page = browse(start, op, lambda u: "/ui/vault/identity/oidc/provider/lab/authorize" in u)
    if not page:
        return False
    u = urllib.parse.urlsplit(page)
    q = dict(urllib.parse.parse_qsl(u.query))
    tok = http("POST", f"{V}/v1/auth/userpass/login/jasper", {"password": "pw"})[1]["auth"]["client_token"]
    code, out = http("GET", f"{V}{u.path.replace('/ui/vault/', '/v1/')}?{urllib.parse.urlencode(q)}",
                     headers={"X-Vault-Token": tok})
    print("vault authorize with user token:", code)
    if code != 200:
        return False
    back = q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": out["code"], "state": out["state"]})
    cb = browse(back, op, lambda x: x.startswith(O2_REDIRECT))
    if not cb:
        return False
    code, rh, txt = http("GET", cb, opener=op, raw=True)
    loc = (rh.get("Location") if rh else None) or ""
    print("GET https://o2.test/config/redirect:", code, "Location:", loc[:60], "body:", txt[:200])
    print("cookies:", sorted(c.name for c in jar))
    print("o2 log lines:\n" + o2_logs(r"o2_dex|auth::jwt|exchange_code|JWKS|jwks|kid|token|rustls|/config/redirect", since))
    if code != 302 or "/web/cb" not in loc:
        return False
    code2, _ = http("GET", f"{O2_URL}/api/default/streams", opener=op)
    print("GET /api/default/streams with session cookie:", code2)
    return code2 == 200


def jwks_kids():
    code, j = http("GET", f"{DEX_ISSUER}/keys")
    return sorted(k["kid"] for k in j["keys"]) if code == 200 else (code, j)


def keys_row():
    r = sh("docker", "exec", P + "pg", "psql", "-U", "dex", "-d", "dex", "-tAc",
           "select next_rotation, md5(signing_key::text), length(verification_keys::text) from keys",
           check=False)
    return r.stdout.strip() or r.stderr.strip()


def dex_rss():
    r = sh("docker", "exec", P + "dex", "sh", "-c", "grep VmRSS /proc/1/status", check=False)
    s = sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", P + "dex", check=False)
    return f"{r.stdout.strip()} | docker stats {s.stdout.strip()}"


def main():
    for img in (DEX_IMAGE, O2_IMAGE, "postgres:16-alpine", "haproxy:3.0-alpine"):
        print("image", img, sh("docker", "image", "inspect", "-f", "{{.Os}}/{{.Architecture}}", img).stdout.strip())
    make_certs()
    start_base()
    vid, vsecret = setup_vault()
    start_dex(vid, vsecret)
    print("dex log:", "\n".join(l for l in sh("docker", "logs", P + "dex").stderr.splitlines()
                                 if re.search(r"storage|listen|keys|config issuer", l, re.I))[:1500])
    print("dex tables:", sh("docker", "exec", P + "pg", "psql", "-U", "dex", "-d", "dex", "-tAc",
                            "select string_agg(tablename, ',') from pg_tables where schemaname='public'").stdout.strip())
    start_proxy()
    disc = http("GET", f"{DEX_ISSUER}/.well-known/openid-configuration")[1]
    print("dex discovery via proxy:", {k: disc[k] for k in ("issuer", "token_endpoint", "jwks_uri")})
    start_o2()
    try:
        RESULTS["signin_1"] = sign_in("1 (first)")
        kids1, row1 = jwks_kids(), keys_row()
        print("jwks kids before restart:", kids1, "| keys row:", row1)
        print("dex rss after sign-in 1:", dex_rss())
        sh("docker", "restart", P + "dex")
        wait(f"{DEX_ISSUER}/.well-known/openid-configuration", "dex after restart", P + "dex")
        kids2, row2 = jwks_kids(), keys_row()
        print("jwks kids after restart:", kids2, "| keys row:", row2)
        RESULTS["keys_kept"] = kids1 == kids2 and row1 == row2
        RESULTS["signin_2_after_restart"] = sign_in("2 (Dex restarted, O2 not)")
        print("dex rss after sign-in 2:", dex_rss())
        # Phase 3: force a rotation. Dex caches keys in memory until the
        # cached next_rotation (keyCacher), so a DB edit alone is not seen
        # before then; a restart makes it read the row and rotate at startup.
        print("force rotation:", sh("docker", "exec", P + "pg", "psql", "-U", "dex", "-d", "dex", "-tAc",
                                    "update keys set next_rotation = now() - interval '1 minute'").stdout.strip())
        sh("docker", "restart", P + "dex")
        wait(f"{DEX_ISSUER}/.well-known/openid-configuration", "dex after rotation", P + "dex")
        print("dex rotation log:", [l[-120:] for l in sh("docker", "logs", "--since", "20s", P + "dex").stderr.splitlines()
                                     if "rotat" in l])
        kids3 = jwks_kids()
        print("jwks kids after forced rotation:", kids3, "| keys row:", keys_row())
        RESULTS["rotated"] = kids3 != kids2
        if RESULTS["rotated"]:
            RESULTS["signin_3_after_rotation"] = sign_in("3 (after rotation, O2 not restarted)")
        # Phase 4: a natural rotation. Dex serves /keys with max-age = time to
        # next_rotation; check OpenObserve refetches once that passes.
        sh("docker", "exec", P + "pg", "psql", "-U", "dex", "-d", "dex", "-tAc",
           "update keys set next_rotation = now() + interval '75 seconds'")
        sh("docker", "restart", P + "dex")
        wait(f"{DEX_ISSUER}/.well-known/openid-configuration", "dex phase 4", P + "dex")
        sh("docker", "restart", P + "o2")
        wait(f"http://localhost:{OPORT_PLAIN}/healthz", "openobserve phase 4", P + "o2")
        print("dex /keys Cache-Control:", http("GET", f"{DEX_ISSUER}/keys", raw=True)[1].get("Cache-Control"))
        kids4 = jwks_kids()
        RESULTS["signin_4_before_natural_rotation"] = sign_in("4 (O2 fresh, Dex keys due in ~75s)")
        for _ in range(80):
            time.sleep(3)
            if jwks_kids() != kids4:
                break
        print("jwks kids after natural rotation:", jwks_kids(), "| was", kids4)
        print("dex rotation log:", [l[-90:] for l in sh("docker", "logs", "--since", "4m", P + "dex").stderr.splitlines()
                                     if "rotat" in l])
        RESULTS["natural_rotated"] = jwks_kids() != kids4
        if RESULTS["natural_rotated"]:
            RESULTS["signin_5_after_natural_rotation"] = sign_in("5 (after natural rotation, O2 not restarted)")
            if not RESULTS["signin_5_after_natural_rotation"]:
                # Dex floors max-age at 120s; wait out O2's cached copy.
                time.sleep(130)
                RESULTS["signin_6_after_o2_cache_expiry"] = sign_in("6 (130s later, O2 not restarted)")
        print("dex rss at end:", dex_rss())
    finally:
        if not os.environ.get("KEEP"):
            sh("docker", "rm", "-f", *CONTAINERS, check=False)
            sh("docker", "network", "rm", NET, check=False)
    print("RESULTS:", json.dumps(RESULTS))
    ok = RESULTS.get("signin_1") and RESULTS.get("keys_kept") and RESULTS.get("signin_2_after_restart")
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
