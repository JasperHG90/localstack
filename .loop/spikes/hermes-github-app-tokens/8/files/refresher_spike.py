"""Spike: does github_token_refresher.py keep the file's GitHub token at
>= margin of life, survive Vault outages without emptying the file, and never
leak its Vault token?

Dev Vault 2.0.3 + vault-plugin-secrets-github v2.4.0, base_url at a fake GitHub
API on localhost that mints tokens expiring GH_LIFE s out (scaled down from
3600). The refresher runs with GH_MARGIN_SECONDS=MARGIN (scaled from 1200) and
talks to Vault through a TCP proxy so the harness can refuse connections.
Two outages, each over one refresh window: Vault SIGSTOPped (reads hang), and
the proxy closed (connection refused). Exits 0 only if every assertion holds.
"""

import datetime
import hashlib
import http.server
import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REFRESHER = os.path.join(HERE, "github_token_refresher.py")
VAULT = "/home/vscode/.localstack/bin/vault"
VER = "2.4.0"
REL = f"https://github.com/martinbaillie/vault-plugin-secrets-github/releases/download/v{VER}"
ARCH = {"aarch64": "arm64", "x86_64": "amd64"}[platform.machine()]
ASSET = f"vault-plugin-secrets-github-linux-{ARCH}"
PORT, GH_PORT, PROXY_PORT = 18419, 18418, 18431  # vault dev also binds PORT+1 (cluster)
ADDR = f"http://127.0.0.1:{PORT}"
GH_LIFE, MARGIN, POLL, TIMEOUT = 90, 30, 3, 3
OUTAGE = 20  # < MARGIN, so the old token is still valid when Vault returns
NORMAL_LIFETIMES = 1

minted = {}  # github token -> expires_at epoch (as the plugin sees it)
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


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
            tok = f"ghs_fake{len(minted) + 1:04d}"
            exp = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0) + datetime.timedelta(seconds=GH_LIFE)
            minted[tok] = exp.timestamp()
            self._send(201, {"token": tok, "expires_at": exp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "permissions": req.get("permissions", {}), "repository_selection": "all"})
        else:
            self._send(404, {"message": "not found"})

    def do_DELETE(self):
        self._send(204)


class Proxy:
    """TCP proxy to Vault; down() closes the listener so connects are refused."""

    def __init__(self):
        self.sock = None
        self.up()

    def up(self):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", PROXY_PORT))
        s.listen(16)
        self.sock = s
        threading.Thread(target=self._accept, args=(s,), daemon=True).start()

    def down(self):
        s, self.sock = self.sock, None
        s.shutdown(socket.SHUT_RDWR)
        s.close()

    def _accept(self, s):
        while True:
            try:
                c, _ = s.accept()
            except OSError:
                return
            u = socket.create_connection(("127.0.0.1", PORT))
            for a, b in ((c, u), (u, c)):
                threading.Thread(target=self._pump, args=(a, b), daemon=True).start()

    @staticmethod
    def _pump(a, b):
        try:
            while data := a.recv(65536):
                b.sendall(data)
        except OSError:
            pass
        finally:
            for x in (a, b):
                try:
                    x.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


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


def plugin_binary(plugins):
    sums = urllib.request.urlopen(f"{REL}/SHA256SUMS").read().decode()
    want = next(l.split()[0] for l in sums.splitlines() if l.split()[1].lstrip("*") == ASSET)
    binpath = os.path.join(plugins, "vault-plugin-secrets-github")
    with urllib.request.urlopen(f"{REL}/{ASSET}") as r, open(binpath, "wb") as f:
        shutil.copyfileobj(r, f)
    os.chmod(binpath, 0o755)
    got = hashlib.sha256(open(binpath, "rb").read()).hexdigest()
    assert got == want, "sha256 mismatch"
    return got


samples = []  # (t, token or None, raw length)


def sample(dest, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            raw = open(dest).read()
        except FileNotFoundError:
            raw = None
        tok = raw.strip() if raw else None
        samples.append((time.time(), tok, -1 if raw is None else len(raw)))
        time.sleep(1)


def current(dest):
    return open(dest).read().strip()


def outage(name, dest, stop, start):
    """Stop Vault just before the next refresh is due; return (prev, t_back, t_new)."""
    prev = current(dest)
    due = minted[prev] - MARGIN
    sample(dest, max(0, due - 2 - time.time()))
    t_stop = time.time()
    stop()
    sample(dest, OUTAGE)
    held = [s for s in samples if t_stop <= s[0]]
    check(all(s[1] == prev for s in held),
          f"[{name}] file kept the previous token for the whole {OUTAGE}s outage ({len(held)} samples)")
    check(all(s[2] > 0 for s in held), f"[{name}] file never missing or empty during the outage")
    left_at_return = minted[prev] - time.time()
    t_back = time.time()
    start()
    deadline = t_back + POLL + TIMEOUT + 5
    while time.time() < deadline and current(dest) == prev:
        sample(dest, 1)
    t_new = time.time()
    new = current(dest)
    check(new != prev and new in minted,
          f"[{name}] recovered: new token {t_new - t_back:.1f}s after Vault returned "
          f"(old one had {left_at_return:.0f}s left)")
    return t_stop, t_new


def main():
    work = tempfile.mkdtemp(prefix="ghrefresh-")
    plugins = os.path.join(work, "plugins")
    shared = os.path.join(work, "alloc")
    secrets = os.path.join(work, "secrets")
    for d in (plugins, shared, secrets):
        os.makedirs(d)
    sha = plugin_binary(plugins)
    gh = http.server.ThreadingHTTPServer(("127.0.0.1", GH_PORT), FakeGitHub)
    threading.Thread(target=gh.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if not k.startswith("VAULT_")}
    vlog = open(os.path.join(work, "server.log"), "w")
    vproc = subprocess.Popen([VAULT, "server", "-dev", "-dev-root-token-id=root",
                              f"-dev-listen-address=127.0.0.1:{PORT}", f"-dev-plugin-dir={plugins}"],
                             env=env, stdout=vlog, stderr=vlog)
    rproc = None
    proxy = None
    rout_path = os.path.join(work, "refresher.out")
    try:
        for _ in range(50):
            if vault("status")[0] == 0:
                break
            time.sleep(0.2)
        print(must("version"), "| refresher python", sys.version.split()[0])
        must("plugin", "register", f"-sha256={sha}", "-command=vault-plugin-secrets-github", "secret", "ghp")
        keyfile = os.path.join(work, "k.pem")
        subprocess.run(["openssl", "genrsa", "-traditional", "-out", keyfile, "2048"], check=True, capture_output=True)
        must("secrets", "enable", "-path=github", "-plugin-name=ghp", "plugin")
        must("write", "github/config", "app_id=1", f"prv_key=@{keyfile}", f"base_url=http://127.0.0.1:{GH_PORT}/")
        must("write", "github/permissionset/hermes", "-",
             stdin=json.dumps({"installation_id": 42, "permissions": {"contents": "write", "metadata": "read"}}))
        must("policy", "write", "hermes-gh", "-", stdin='path "github/token/hermes" { capabilities = ["read"] }')
        vtok = json.loads(must("token", "create", "-format=json", "-policy=hermes-gh", "-no-default-policy"))["auth"]["client_token"]
        token_file = os.path.join(secrets, "vault_token")
        with open(token_file, "w") as f:
            f.write(vtok)

        proxy = Proxy()
        dest = os.path.join(shared, "github_token")
        renv = {k: v for k, v in os.environ.items() if not k.startswith(("VAULT_", "GH_"))}
        renv.update(VAULT_ADDR=f"http://127.0.0.1:{PROXY_PORT}", VAULT_TOKEN_FILE=token_file,
                    GH_TOKEN_FILE=dest, GH_MARGIN_SECONDS=str(MARGIN), GH_POLL_SECONDS=str(POLL),
                    GH_VAULT_TIMEOUT_SECONDS=str(TIMEOUT))
        rout = open(rout_path, "w")
        rproc = subprocess.Popen([sys.executable, "-I", REFRESHER], env=renv, stdout=rout, stderr=rout)
        t0 = time.time()
        while not os.path.exists(dest) and time.time() - t0 < 15:
            time.sleep(0.2)
        check(os.path.exists(dest), f"first token written {time.time() - t0:.1f}s after start")

        sample(dest, NORMAL_LIFETIMES * GH_LIFE)
        a_stop, a_new = outage("vault SIGSTOP, reads hang", dest,
                               lambda: os.kill(vproc.pid, signal.SIGSTOP), lambda: os.kill(vproc.pid, signal.SIGCONT))
        sample(dest, GH_LIFE - MARGIN + 5)
        b_stop, b_new = outage("proxy closed, connect refused", dest, proxy.down, proxy.up)
        sample(dest, GH_LIFE - MARGIN + 5)

        windows = [(a_stop, a_new), (b_stop, b_new)]
        steady = [s for s in samples if s[1] and not any(a <= s[0] <= b for a, b in windows)]
        lefts = [minted[s[1]] - s[0] for s in steady if s[1] in minted]
        allleft = [minted[s[1]] - s[0] for s in samples if s[1] in minted]
        tokens = {s[1] for s in samples if s[1]}
        span = samples[-1][0] - samples[0][0]
        check(span >= 3 * GH_LIFE, f"sampled {len(samples)} times over {span:.0f}s = {span / GH_LIFE:.1f} token lifetimes")
        check(len(lefts) == len(steady), "every sampled token is one the fake GitHub minted")
        check(min(lefts) >= MARGIN - POLL,
              f"outside outages, min life left in file {min(lefts):.1f}s >= margin {MARGIN} - poll {POLL}")
        check(min(allleft) > 0, f"including outages, file never held an expired token (min {min(allleft):.1f}s)")
        check(all(s[2] > 0 for s in samples), "file never missing or empty after the first write")
        print(f"     tokens seen in file: {len(tokens)}, minted: {len(minted)}")
        check(rproc.poll() is None, "refresher still running at the end")
        check(not [f for f in os.listdir(shared) if f.startswith(".gh-token-")], "no temp files left in the shared dir")
        check(oct(os.stat(dest).st_mode & 0o777) == "0o644", f"file mode {oct(os.stat(dest).st_mode & 0o777)}")
    finally:
        if rproc:
            rproc.terminate()
            rproc.wait(timeout=10)
        try:
            os.kill(vproc.pid, signal.SIGCONT)
        except ProcessLookupError:
            pass
        vproc.terminate()
        vproc.wait(timeout=20)
        gh.shutdown()
        if proxy and proxy.sock:
            proxy.down()
        vlog.close()

    rlog = open(rout_path).read()
    print("---- refresher output ----\n" + rlog.rstrip() + "\n--------------------------")
    leaks = [p for p in (rout_path, dest) if vtok in open(p).read()]
    for root, _, files in os.walk(shared):
        leaks += [os.path.join(root, f) for f in files if vtok in open(os.path.join(root, f), errors="ignore").read()]
    check(not leaks, f"Vault token absent from the token file, shared dir and refresher output (hits: {len(leaks)})")
    check(not any(t in rlog for t in minted), "no GitHub token in the refresher output")
    check(open(dest).read().count("\n") == 1, "token file holds one line")
    print(f"\n{len(fails)} failed")
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
