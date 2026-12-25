"""Spike: does vault-plugin-secrets-github v2.4.0 load in Vault 2.0.3?

Registers the plugin by SHA-256 from a plugin_directory on a non-dev server
(file storage), mounts it, writes a config with a throwaway RSA key and a
permission set, tries to mint (expected to fail: no real App), restarts Vault,
unseals, and checks the mount and config survived. Exits 0 only if every
step that must work did.
"""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

VAULT = "/home/vscode/.localstack/bin/vault"
VER = "2.4.0"
REL = f"https://github.com/martinbaillie/vault-plugin-secrets-github/releases/download/v{VER}"
ARCH = {"aarch64": "arm64", "x86_64": "amd64"}[platform.machine()]
ASSET = f"vault-plugin-secrets-github-linux-{ARCH}"
PORT = 18299
ADDR = f"http://127.0.0.1:{PORT}"

work = tempfile.mkdtemp(prefix="ghplugin-")
plugins = os.path.join(work, "plugins")
data = os.path.join(work, "data")
os.makedirs(plugins)
os.makedirs(data)
env = {k: v for k, v in os.environ.items() if not k.startswith("VAULT_")}
env["VAULT_ADDR"] = ADDR
failures = []


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}".rstrip())
    if not ok:
        failures.append(name)


def vault(*args, token=None, stdin=None):
    e = dict(env)
    if token:
        e["VAULT_TOKEN"] = token
    r = subprocess.run([VAULT, *args], env=e, capture_output=True, text=True, input=stdin)
    return r.returncode, (r.stdout + r.stderr).strip()


sums = urllib.request.urlopen(f"{REL}/SHA256SUMS").read().decode()
want = next(l.split()[0] for l in sums.splitlines() if l.split()[1].lstrip("*") == ASSET)
binpath = os.path.join(plugins, "vault-plugin-secrets-github")
with urllib.request.urlopen(f"{REL}/{ASSET}") as r, open(binpath, "wb") as f:
    shutil.copyfileobj(r, f)
os.chmod(binpath, 0o755)
got = hashlib.sha256(open(binpath, "rb").read()).hexdigest()
check("asset sha256 matches SHA256SUMS", got == want, f"{ASSET} {got}")
print("linux assets in SHA256SUMS:", sorted(l.split()[1] for l in sums.splitlines() if "-linux-" in l and "sbom" not in l))

hcl = os.path.join(work, "vault.hcl")
open(hcl, "w").write(f"""
storage "file" {{ path = "{data}" }}
listener "tcp" {{ address = "127.0.0.1:{PORT}" tls_disable = true }}
plugin_directory = "{plugins}"
api_addr = "{ADDR}"
disable_mlock = true
""")

log = open(os.path.join(work, "server.log"), "w")
proc = None


def start():
    global proc
    proc = subprocess.Popen([VAULT, "server", f"-config={hcl}"], env=env, stdout=log, stderr=log)
    for _ in range(50):
        rc, _ = vault("status")
        if rc in (0, 2):
            return
        time.sleep(0.2)
    raise SystemExit("vault did not start")


def stop():
    proc.terminate()
    proc.wait(timeout=20)


try:
    start()
    rc, out = vault("operator", "init", "-key-shares=1", "-key-threshold=1", "-format=json")
    init = json.loads(out)
    key, root = init["unseal_keys_b64"][0], init["root_token"]
    check("unseal", vault("operator", "unseal", key)[0] == 0)

    rc, out = vault("plugin", "register", f"-sha256={got}", "-command=vault-plugin-secrets-github",
                    "secret", "github", token=root)
    check("plugin register by sha256", rc == 0, out)
    rc, out = vault("plugin", "list", "-format=json", "-detailed", "secret", token=root)
    check("plugin listed in catalog", rc == 0 and '"github"' in out,
          " ".join(l.strip() for l in out.splitlines() if "github" in l or "sha" in l or "version" in l))
    rc, out = vault("plugin", "register", "-sha256=" + "0" * 64, "-command=vault-plugin-secrets-github",
                    "secret", "github-badsha", token=root)
    rc2, out2 = vault("secrets", "enable", "-path=bad", "-plugin-name=github-badsha", "plugin", token=root)
    check("wrong sha256 is refused at mount", rc2 != 0, f"register rc={rc}; enable rc={rc2}: {out2}")

    rc, out = vault("secrets", "enable", "-path=github", "-plugin-name=github", "plugin", token=root)
    check("secrets enable -plugin-name=github plugin", rc == 0, out)

    keyfile = os.path.join(work, "throwaway.pem")
    subprocess.run(["openssl", "genrsa", "-traditional", "-out", keyfile, "2048"], check=True, capture_output=True)
    rc, out = vault("write", "github/config", "app_id=123456", f"prv_key=@{keyfile}", token=root)
    check("write github/config with throwaway key", rc == 0, out)
    rc, out = vault("read", "-format=json", "github/config", token=root)
    check("read github/config", rc == 0, out)

    ps = json.dumps({"org_name": "example-user", "repositories": ["example-repo"],
                     "permissions": {"contents": "write", "pull_requests": "write", "actions": "read",
                                     "issues": "write", "metadata": "read"}})
    rc, out = vault("write", "github/permissionset/hermes", "-", token=root, stdin=ps)
    check("write permissionset with 5 permissions + repositories + org_name", rc == 0, out)
    rc, out = vault("read", "-format=json", "github/permissionset/hermes", token=root)
    check("read permissionset", rc == 0, out)

    rc, out = vault("read", "github/token/hermes", token=root)
    print(f"mint attempt (expected to fail, no real App): rc={rc}\n{out}")
    rc, out = vault("read", "github/token", "installation_id=1", token=root)
    print(f"mint attempt by installation_id (expected to fail): rc={rc}\n{out}")

    stop()
    start()
    check("unseal after restart", vault("operator", "unseal", key)[0] == 0)
    rc, out = vault("secrets", "list", "-format=json", token=root)
    check("github/ mount survives restart", rc == 0 and '"github/"' in out,
          json.dumps(json.loads(out).get("github/", {}).get("running_sha256")) if rc == 0 else out)
    rc, out = vault("read", "-format=json", "github/config", token=root)
    check("config readable after restart (plugin process relaunched)", rc == 0, out)
    rc, out = vault("read", "-format=json", "github/permissionset/hermes", token=root)
    check("permissionset survives restart", rc == 0)
finally:
    if proc and proc.poll() is None:
        stop()
    log.close()
    print("---- server.log (plugin lines) ----")
    for line in open(os.path.join(work, "server.log")):
        if ("plugin" in line.lower() or "error" in line.lower()) and "Environment Variables" not in line:
            print(line.rstrip())
    shutil.rmtree(work, ignore_errors=True)

print("FAILURES:", failures)
sys.exit(1 if failures else 0)
