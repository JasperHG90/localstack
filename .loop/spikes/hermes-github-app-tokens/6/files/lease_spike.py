"""Spike: what lease does vault-plugin-secrets-github v2.4.0 put on a token read,
and how much life does that leave a token in a Nomad-rendered file?

Runs a dev Vault 2.0.3 with the plugin, pointed (base_url) at a fake GitHub API
on localhost that mints a token expiring in 3600 s and logs revocations. No real
GitHub App is involved. Measures, per mount tune:
  - lease_duration and renewable on `vault read github/token/hermes`
  - whether `vault lease renew` works
  - whether Vault revokes the token upstream when a clamped lease ends
Then applies consul-template v0.42.0's non-renewable re-fetch rule (fetch again
at lease * U(0.85, 0.95), threshold 0.90 that Nomad 2.0.4 does not expose) to
give the worst-case life left in the file. Exits 0 only if the read is
leaseless or renewable (the risk does not hold).
"""

import datetime
import hashlib
import http.server
import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request

VAULT = "/home/vscode/.localstack/bin/vault"
VER = "2.4.0"
REL = f"https://github.com/martinbaillie/vault-plugin-secrets-github/releases/download/v{VER}"
ARCH = {"aarch64": "arm64", "x86_64": "amd64"}[platform.machine()]
ASSET = f"vault-plugin-secrets-github-linux-{ARCH}"
PORT, GH_PORT = 18399, 18398
ADDR = f"http://127.0.0.1:{PORT}"
GH_LIFE = 3600

events = []
counter = [0]


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=None):
        raw = json.dumps(body).encode() if body is not None else b""
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        req = json.loads(self.rfile.read(n) or b"{}")
        if self.path.endswith("/access_tokens"):
            counter[0] += 1
            tok = f"ghs_fake{counter[0]:04d}"
            exp = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=GH_LIFE)
            events.append(("mint", tok, time.time()))
            self._send(201, {"token": tok, "expires_at": exp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "permissions": req.get("permissions", {}), "repository_selection": "all"})
        else:
            self._send(404, {"message": "not found"})

    def do_DELETE(self):
        if self.path == "/installation/token":
            tok = (self.headers.get("Authorization") or "").split()[-1]
            events.append(("revoke", tok, time.time()))
            self._send(204)
        else:
            self._send(404, {"message": "not found"})


def vault(*args, stdin=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("VAULT_")}
    env.update(VAULT_ADDR=ADDR, VAULT_TOKEN="root")
    r = subprocess.run([VAULT, *args], env=env, capture_output=True, text=True, input=stdin)
    return r.returncode, (r.stdout + r.stderr).strip()


def must(*args, stdin=None):
    rc, out = vault(*args, stdin=stdin)
    if rc != 0:
        raise SystemExit(f"vault {' '.join(args)} failed: {out}")
    return out


def mint(mount):
    s = json.loads(must("read", "-format=json", f"{mount}/token/hermes"))
    return s["lease_id"], s["lease_duration"], s["renewable"], s["data"]["token"], s.get("warnings")


work = tempfile.mkdtemp(prefix="ghlease-")
plugins = os.path.join(work, "plugins")
os.makedirs(plugins)
sums = urllib.request.urlopen(f"{REL}/SHA256SUMS").read().decode()
want = next(l.split()[0] for l in sums.splitlines() if l.split()[1].lstrip("*") == ASSET)
binpath = os.path.join(plugins, "vault-plugin-secrets-github")
with urllib.request.urlopen(f"{REL}/{ASSET}") as r, open(binpath, "wb") as f:
    shutil.copyfileobj(r, f)
os.chmod(binpath, 0o755)
got = hashlib.sha256(open(binpath, "rb").read()).hexdigest()
assert got == want, "sha256 mismatch"

gh = http.server.ThreadingHTTPServer(("127.0.0.1", GH_PORT), FakeGitHub)
threading.Thread(target=gh.serve_forever, daemon=True).start()

env = {k: v for k, v in os.environ.items() if not k.startswith("VAULT_")}
log = open(os.path.join(work, "server.log"), "w")
proc = subprocess.Popen([VAULT, "server", "-dev", "-dev-root-token-id=root",
                         f"-dev-listen-address=127.0.0.1:{PORT}", f"-dev-plugin-dir={plugins}"],
                        env=env, stdout=log, stderr=log)
risk_holds = True
try:
    for _ in range(50):
        if vault("status")[0] == 0:
            break
        time.sleep(0.2)
    print(must("version"))
    must("plugin", "register", f"-sha256={got}", "-command=vault-plugin-secrets-github", "secret", "ghp")
    keyfile = os.path.join(work, "k.pem")
    subprocess.run(["openssl", "genrsa", "-traditional", "-out", keyfile, "2048"], check=True, capture_output=True)
    ps = json.dumps({"installation_id": 42, "permissions": {"contents": "write", "metadata": "read"}})
    tunes = {"github": [], "gh30m": ["-max-lease-ttl=30m"], "gh20s": ["-max-lease-ttl=20s"],
             "ghdef10m": ["-default-lease-ttl=10m"]}
    for mount, tune in tunes.items():
        must("secrets", "enable", f"-path={mount}", *tune, "-plugin-name=ghp", "plugin")
        must("write", f"{mount}/config", "app_id=1", f"prv_key=@{keyfile}", f"base_url=http://127.0.0.1:{GH_PORT}/")
        must("write", f"{mount}/permissionset/hermes", "-", stdin=ps)
        t = json.loads(must("read", "-format=json", f"sys/mounts/{mount}/tune"))["data"]
        print(f"\n[{mount}] tune default_lease_ttl={t['default_lease_ttl']} max_lease_ttl={t['max_lease_ttl']}")

    results = {}
    for mount in tunes:
        lease_id, dur, ren, tok, warn = mint(mount)
        results[mount] = (lease_id, dur, ren, tok)
        print(f"[{mount}] read: lease_duration={dur} renewable={ren} lease_id={'yes' if lease_id else 'none'} warnings={warn}")
    rc, out = vault("lease", "renew", results["github"][0])
    print(f"[github] lease renew: rc={rc} {out.splitlines()[-1] if out else ''}")
    rc, out = vault("lease", "renew", "-increment=7200", results["github"][0])
    print(f"[github] lease renew -increment=7200: rc={rc} {out.splitlines()[-1] if out else ''}")

    tok20 = results["gh20s"][3]
    t0 = next(t for k, tk, t in events if k == "mint" and tk == tok20)
    time.sleep(30)
    rev = [t for k, tk, t in events if k == "revoke" and tk == tok20]
    print(f"[gh20s] upstream revoke of its token after lease end: {'yes, at +%.1fs' % (rev[0] - t0) if rev else 'NO'}")
    others = [tk for k, tk, _ in events if k == "revoke" and tk != tok20]
    print(f"other tokens revoked upstream so far: {others}")

    print("\nconsul-template v0.42.0 non-renewable rule: next fetch at lease*U(0.85,0.95)")
    for mount in tunes:
        _, dur, ren, _ = results[mount]
        if dur == 0 or ren:
            risk_holds = False
        life = min(dur, GH_LIFE)
        print(f"[{mount}] lease {dur}s: file refreshed at {0.85*dur/60:.1f}-{0.95*dur/60:.1f} min; "
              f"token left in file just before refresh >= {(life-0.95*dur)/60:.1f} min "
              f"(<= {(life-0.85*dur)/60:.1f} min)")
finally:
    proc.terminate()
    proc.wait(timeout=20)
    gh.shutdown()
    log.close()
    for line in open(os.path.join(work, "server.log")):
        if "error" in line.lower() and "Environment" not in line:
            print("server.log:", line.rstrip())

raise SystemExit(1 if risk_holds else 0)
