"""Risk 3: with O2_MAP_GROUP_TO_ROLE=true and OpenFGA running, does the Vault
group `admin` (through Dex) give OpenObserve Enterprise v1.2.0's built-in admin
role, or only a custom role of that name? Does a user whose groups match no
role still sign in?

Local docker only, invented users. Chain as spike:openobserve-enterprise/5:
OpenObserve -> Dex v2.44.0 (oidc connector) -> dev Vault 1.18 set up like
oidc.tf's `lab` provider, plus OpenFGA v1.23.0 on Postgres 16.
  jasper: Vault groups admin + developer
  dev:    Vault group developer only
Phases: A jasper signs in; B dev signs in; C root tries custom role `admin`,
then makes custom role `fulladmin` with AllowAll on every resource and adds
jasper to a Vault group `fulladmin`, jasper signs in again; D root promotes
jasper to built-in admin by hand, jasper signs in again (does the mapping
reset it?).
Exits 0 only when the `admin` group alone makes jasper able to manage users
on first sign-in and dev signs in as viewer. The other phases are recorded
either way.
"""

import base64
import json
import os
import posixpath
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

from common import FGA, O2_ENT, ROOT, call, logs, sh, start_pg_fga, wait_http

DEX_IMAGE = "ghcr.io/dexidp/dex:v2.44.0"
NET = "spk3fga-net"
VN, DN, ON, FN, PN = "spk3fga-vault", "spk3fga-dex", "spk3fga-o2", "spk3fga-fga", "spk3fga-pg"
VPORT, OPORT, DPORT, FPORT = 18293, 15293, 15593, 18294
V, O, D = f"http://localhost:{VPORT}", f"http://localhost:{OPORT}", f"http://localhost:{DPORT}"
ISSUER = "http://vault:8200/v1/identity/oidc/provider/lab"
DEX_ISSUER = "http://dex:5556/dex"
O2_REDIRECT = f"{O}/config/redirect"
DEX_SECRET = "dex-static-client-secret"
USERS = {"jasper": ("jasper@example.com", ["admin", "developer"]),
         "dev": ("dev@example.com", ["developer"])}
facts = {}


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


def cleanup():
    sh("docker", "rm", "-f", VN, DN, ON, FN, PN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def setup_vault():
    sh("docker", "run", "-d", "--name", VN, "--network", NET, "--network-alias", "vault",
       "-p", f"{VPORT}:8200", "-e", "VAULT_DEV_ROOT_TOKEN_ID=root",
       "-e", "VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200", "hashicorp/vault:1.18")
    wait_http(f"{V}/v1/sys/health", "vault", VN)
    vault("POST", "sys/auth/userpass", {"type": "userpass"})
    accessor = vault("GET", "sys/auth")["data"]["userpass/"]["accessor"]
    groups = {}
    for user, (email, gs) in USERS.items():
        vault("POST", f"auth/userpass/users/{user}", {"password": "pw"})
        ent = vault("POST", "identity/entity", {"name": user, "metadata": {"email": email}})["data"]["id"]
        vault("POST", "identity/entity-alias", {"name": user, "canonical_id": ent, "mount_accessor": accessor})
        for g in gs:
            groups.setdefault(g, []).append(ent)
    gids = {g: vault("POST", "identity/group", {"name": g, "type": "internal",
                                                 "member_entity_ids": ents})["data"]["id"]
            for g, ents in groups.items()}
    key = {"algorithm": "RS256", "rotation_period": 86400, "verification_ttl": 86400}
    vault("POST", "identity/oidc/key/lab", key)
    vault("POST", "identity/oidc/scope/groups", {"template": '{"groups":{{identity.entity.groups.names}}}'})
    vault("POST", "identity/oidc/scope/email", {"template": '{"email":{{identity.entity.metadata.email}}}'})
    vault("POST", "identity/oidc/assignment/openobserve", {"group_ids": list(gids.values()), "entity_ids": []})
    vault("POST", "identity/oidc/client/openobserve", {
        "key": "lab", "redirect_uris": [f"{DEX_ISSUER}/callback"], "assignments": ["openobserve"],
        "client_type": "confidential", "id_token_ttl": 3600, "access_token_ttl": 3600})
    c = vault("GET", "identity/oidc/client/openobserve")["data"]
    vault("POST", "identity/oidc/key/lab", {**key, "allowed_client_ids": [c["client_id"]]})
    vault("POST", "identity/oidc/provider/lab", {
        "issuer": "http://vault:8200", "allowed_client_ids": [c["client_id"]],
        "scopes_supported": ["groups", "email"]})
    return c["client_id"], c["client_secret"], gids


def vault_add_group(name, user):
    ent = vault("GET", f"identity/entity/name/{user}")["data"]["id"]
    gid = vault("POST", "identity/group", {"name": name, "type": "internal",
                                           "member_entity_ids": [ent]})["data"]["id"]
    a = vault("GET", "identity/oidc/assignment/openobserve")["data"]
    vault("POST", "identity/oidc/assignment/openobserve",
          {"group_ids": a["group_ids"] + [gid], "entity_ids": a.get("entity_ids") or []})


def start_dex(cid, secret):
    cfg = {
        "issuer": DEX_ISSUER, "storage": {"type": "memory"}, "web": {"http": "0.0.0.0:5556"},
        "oauth2": {"skipApprovalScreen": True}, "enablePasswordDB": False,
        "staticClients": [{"id": "openobserve", "name": "OpenObserve", "secret": DEX_SECRET,
                           "redirectURIs": [O2_REDIRECT]}],
        "connectors": [{"type": "oidc", "id": "vault", "name": "Vault", "config": {
            "issuer": ISSUER, "clientID": cid, "clientSecret": secret,
            "redirectURI": f"{DEX_ISSUER}/callback", "scopes": ["openid", "email", "groups"],
            "insecureSkipEmailVerified": True, "insecureEnableGroups": True,
            "userNameKey": "email"}}],
    }
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "config.json"), "w") as f:
        json.dump(cfg, f)
    os.chmod(d, 0o755)
    os.chmod(os.path.join(d, "config.json"), 0o644)
    sh("docker", "run", "-d", "--name", DN, "--network", NET, "--network-alias", "dex",
       "-p", f"{DPORT}:5556", "-v", f"{d}:/cfg:ro", DEX_IMAGE, "dex", "serve", "/cfg/config.json")
    wait_http(f"{D}/dex/.well-known/openid-configuration", "dex", DN)


O2_ENV = {
    "ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data/",
    "ZO_WEB_URL": O, "ZO_TELEMETRY": "false",
    "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FN}:8080",
    "O2_DEX_ENABLED": "true", "O2_DEX_BASE_URL": DEX_ISSUER,
    "O2_DEX_CLIENT_ID": "openobserve", "O2_DEX_CLIENT_SECRET": DEX_SECRET,
    "O2_DEX_SCOPES": "openid profile email groups offline_access",
    "O2_DEX_REDIRECT_URL": O2_REDIRECT, "O2_CALLBACK_URL": f"{O}/web/cb",
    "O2_DEX_GROUP_CLAIM": "groups", "O2_DEX_DEFAULT_ORG": "default",
    "O2_DEX_DEFAULT_ROLE": "viewer", "O2_MAP_GROUP_TO_ROLE": "true",
    "O2_DEX_NATIVE_LOGIN_ENABLED": "true",
}


def start_o2():
    print("o2 env:")
    for k, v in sorted(O2_ENV.items()):
        print(f"  {k}={'<redacted>' if 'SECRET' in k or 'PASSWORD' in k else v}")
    args = ["docker", "run", "-d", "--name", ON, "--network", NET, "-p", f"{OPORT}:5080"]
    for k, v in O2_ENV.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{O}/healthz", "openobserve", ON)
    time.sleep(4)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def to_host(u):
    return u.replace("http://vault:8200", V).replace("http://dex:5556", D)


def browse(url, op, stop):
    for _ in range(10):
        u = urllib.parse.urlsplit(to_host(url))
        u = u._replace(path=posixpath.normpath(u.path))
        url = urllib.parse.urlunsplit(u)
        if stop(url):
            return url
        code, rh, _ = http("GET", url.replace(" ", "%20"), opener=op, raw=True)
        loc = rh.get("Location") if rh else None
        if not loc:
            return None
        url = urllib.parse.urljoin(url, loc)
    return None


def sign_in(user):
    """Browser-less Dex -> Vault sign-in; returns (ok, opener with the session cookie)."""
    jar = CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)
    _, start = http("GET", f"{O}/config/dex_login", opener=op)
    page = browse(start, op, lambda u: "/ui/vault/identity/oidc/provider/lab/authorize" in u)
    if not page:
        return False, op, "never reached Vault's authorize page"
    u = urllib.parse.urlsplit(page)
    q = dict(urllib.parse.parse_qsl(u.query))
    tok = http("POST", f"{V}/v1/auth/userpass/login/{user}", {"password": "pw"})[1]["auth"]["client_token"]
    code, out = http("GET", f"{V}{u.path.replace('/ui/vault/', '/v1/')}?{urllib.parse.urlencode(q)}",
                     headers={"X-Vault-Token": tok})
    if code != 200:
        return False, op, f"vault authorize {code} {out}"
    back = q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": out["code"], "state": out["state"]})
    cb = browse(back, op, lambda x: x.startswith(O2_REDIRECT))
    if not cb:
        return False, op, "never got back to /config/redirect"
    code, rh, txt = http("GET", cb, opener=op, raw=True)
    loc = (rh.get("Location") if rh else None) or ""
    ok = code == 302 and "/web/cb" in loc and any(c.name == "auth_tokens" for c in jar)
    return ok, op, f"/config/redirect {code} -> {loc[:40]} {txt[:120]}"


def root(method, path, body=None):
    return call(O, method, path, ROOT, body)


def describe(email):
    _, b = root("GET", "/api/organizations")
    orgs = [o["identifier"] for o in json.loads(b)["data"]]
    rows = []
    for org in orgs:
        s, b = root("GET", f"/api/{org}/users")
        for x in (json.loads(b).get("data", []) if s == 200 else []):
            if x.get("email") == email:
                rows.append({"org": org, "role": x.get("role"), "custom_role": x.get("custom_role"),
                             "is_external": x.get("is_external")})
    s, b = root("GET", "/api/default/roles")
    roles = json.loads(b) if s == 200 else f"{s} {b}"
    bound = {}
    for r in roles if isinstance(roles, list) else []:
        s2, b2 = root("GET", f"/api/default/roles/{r}/users")
        bound[r] = json.loads(b2) if s2 == 200 else s2
    return {"orgs": orgs, "user_rows": rows, "custom_roles": roles, "role_members": bound}


def probe(op, tag):
    """What the session cookie can do."""
    res = {}
    res["GET streams"] = http("GET", f"{O}/api/default/streams", opener=op)[0]
    res["GET users"] = http("GET", f"{O}/api/default/users", opener=op)[0]
    res["POST users"] = http("POST", f"{O}/api/default/users", {
        "email": f"made-by-{tag}@example.com", "password": "Made#pass12345678",
        "first_name": "m", "last_name": "x", "role": "viewer"}, opener=op)[0]
    res["POST roles"] = http("POST", f"{O}/api/default/roles", {"role": f"r-{tag}"}, opener=op)[0]
    return res


def phase(name, user):
    email = USERS[user][0]
    ok, op, why = sign_in(user)
    d = describe(email)
    p = probe(op, name.split()[0].lower()) if ok else {}
    print(f"\n=== {name}: {user} ({USERS[user][1] if user in USERS else ''})")
    print("  sign-in:", "OK" if ok else "FAIL", why)
    print("  state:", json.dumps(d))
    print("  session can:", p)
    facts[name] = {"signed_in": ok, **d, "probe": p}
    return ok, d, p


def o2_logs(pattern):
    lines = logs(ON).splitlines()
    return [l[33:][:260] for l in lines if re.search(pattern, l)]


cleanup()
sh("docker", "network", "create", NET)
try:
    start_pg_fga(NET, PN, FN, FPORT)
    cid, secret, _ = setup_vault()
    start_dex(cid, secret)
    start_o2()
    print("custom roles before any sign-in:", root("GET", "/api/default/roles"))

    okA, dA, pA = phase("A first sign-in", "jasper")
    okB, dB, pB = phase("B no-match sign-in", "dev")

    print("\n=== C custom roles")
    s, b = root("POST", "/api/default/roles", {"role": "admin"})
    print("  root POST custom role named 'admin':", s, b)
    facts["custom role admin"] = (s, b)
    s, b = root("GET", "/api/default/resources")
    keys = sorted({r["key"] for r in json.loads(b)}) if s == 200 else []
    print(f"  resources: {len(keys)}")
    s, b = root("POST", "/api/default/roles", {"role": "fulladmin"})
    print("  root POST custom role 'fulladmin':", s, b)
    s, b = root("PUT", "/api/default/roles/fulladmin", {
        "add": [{"object": f"{k}:_all_default", "permission": "AllowAll"} for k in keys],
        "remove": [], "add_users": [], "remove_users": []})
    print("  grant AllowAll on every resource:", s, b[:200])
    s, b = root("PUT", "/api/default/roles/fulladmin", {
        "add": [{"object": f"{k}:_all_default", "permission": "AllowAll"} for k in keys],
        "remove": [], "add_users": [], "remove_users": []})
    print("  grant again (idempotent push):", s, b[:200])
    facts["regrant"] = s
    s, b = root("POST", "/api/default/roles", {"role": "fulladmin"})
    print("  POST fulladmin again:", s, b[:200])
    facts["recreate"] = s
    s, b = root("GET", "/api/default/roles/fulladmin/permissions/stream")
    print("  GET permissions stream:", s, b[:300])
    vault_add_group("fulladmin", "jasper")
    okC, dC, pC = phase("C fulladmin sign-in", "jasper")

    print("\n=== D root promotes jasper to built-in admin by hand")
    s, b = root("PUT", "/api/default/users/jasper@example.com", {"role": "admin"})
    print("  root PUT user role admin:", s, b)
    print("  jasper rows after promote:", describe("jasper@example.com")["user_rows"])
    okD, dD, pD = phase("D after promotion sign-in", "jasper")

    print("\no2 log lines (mapping, roles, errors):")
    for l in o2_logs(r"auth::jwt|group_to_custom_role|FOREIGN|foreign key|SqliteError|panicked|"
                     r"Invalid role|standard role|User removed|ERROR db::"):
        print("   ", l)
finally:
    if "KEEP" not in sys.argv:
        cleanup()

rowA = dA["user_rows"][0] if dA["user_rows"] else {}
rowB = dB["user_rows"][0] if dB["user_rows"] else {}
admin_via_group = okA and rowA.get("role") == "admin" and pA.get("POST users") == 200
dev_viewer = okB and rowB.get("role") == "viewer" and pB.get("GET streams") == 200
print("\nVERDICT:")
print(f"  admin group gives built-in admin: {admin_via_group} (role={rowA.get('role')}, "
      f"POST users={pA.get('POST users')})")
print(f"  developer-only user signs in as viewer: {dev_viewer} (role={rowB.get('role')})")
print(f"  orgs after all sign-ins: {dD['orgs']}")
print(f"  fulladmin custom role lets jasper POST users: {pC.get('POST users')}, "
      f"POST roles: {pC.get('POST roles')}")
print(f"  hand promotion kept after sign-in: role={dD['user_rows'][0].get('role') if dD['user_rows'] else None}, "
      f"POST users={pD.get('POST users')}")
print("images:", O2_ENT, DEX_IMAGE, "hashicorp/vault:1.18", FGA, "PostgreSQL 16 (alpine apk)")
fulladmin_ok = okC and pC.get("POST users") == 200 and pC.get("POST roles") == 200
print(f"  fulladmin path gives admin rights: {fulladmin_ok}; regrant status {facts.get('regrant')}; recreate status {facts.get('recreate')}")
sys.exit(0 if fulladmin_ok and dev_viewer and facts.get("regrant") == 200 else 1)
