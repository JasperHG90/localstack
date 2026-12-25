"""Is the `nomad alloc logs` failure an ACL deny raised before any file is opened?

Uses only the session's deploy token (from `localstack env`). Prints exit codes
and error lines, never log content (stdout of `alloc logs` goes to DEVNULL).
Exits 0 only when every failure is Nomad's ACL sentinel and the v2.0.4 source
shows the read-logs check runs before the log files are opened.
"""

import os
import re
import shlex
import subprocess
import sys
import urllib.request

ALLOCS = {
    "86f8f544": "orangepi4a",
    "796e24ac": "jetson-orin-nano",
    "69564a85": "radxa-dragon-q6a",
    "87b086dc": "firebat",
    "2ce2c0c4": "ubuntu",
}
TAG = "v2.0.4"
RAW = f"https://raw.githubusercontent.com/hashicorp/nomad/{TAG}/"

ok = True


def fail(msg):
    global ok
    ok = False
    print("FAIL:", msg)


env = dict(os.environ)
out = subprocess.run(["localstack", "env"], capture_output=True, text=True, check=True).stdout
for line in out.splitlines():
    if line.startswith("export "):
        k, _, v = line[len("export "):].partition("=")
        env[k] = shlex.split(v)[0] if v else ""
print("token policies:", subprocess.run(
    ["nomad", "acl", "token", "self", "-json"], env=env, capture_output=True, text=True
).stdout.count('"deploy"') and "includes deploy" or "unknown")

print("\n== live: alloc status vs alloc logs (deploy token) ==")
acl_sentinel = re.compile(r"Unexpected response code: (403|500) \(Permission denied\)")
os_error = re.compile(r"open \S+: permission denied")
codes = {}
for alloc, node in ALLOCS.items():
    st = subprocess.run(["nomad", "alloc", "status", alloc], env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    lg = subprocess.run(["nomad", "alloc", "logs", "-tail", "-n", "1", alloc, "alloy"], env=env,
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    err = [l for l in lg.stderr.splitlines() if l.strip()]
    errline = err[-1] if err else ""
    print(f"{alloc} {node:18} status_exit={st.returncode} logs_exit={lg.returncode} err={errline!r}")
    if st.returncode != 0:
        fail(f"{alloc}: alloc status failed: {st.stderr.strip()[-200:]}")
    if lg.returncode == 0:
        print(f"  note: {alloc} logs readable now (grant already applied?)")
        continue
    if os_error.search(lg.stderr):
        fail(f"{alloc}: OS file-mode error seen")
    m = acl_sentinel.search(lg.stderr)
    if not m:
        fail(f"{alloc}: error is not the ACL sentinel")
    else:
        codes[node] = m.group(1)
print("codes by node:", codes)

print(f"\n== source: hashicorp/nomad {TAG} ==")


def src(path):
    with urllib.request.urlopen(RAW + path, timeout=30) as r:
        return r.read().decode()


def check(path, pattern, what):
    text = src(path)
    idx = text.find(pattern)
    print(f"{'ok  ' if idx >= 0 else 'MISS'} {path}: {what}")
    if idx < 0:
        fail(f"{path}: {what}")
    return text, idx


check("nomad/structs/errors.go", 'errPermissionDenied           = "Permission denied"',
      "sentinel text is 'Permission denied'")

# Server side: ACL check with nil code (=> HTTP 500) before any forwarding to a client.
srv, _ = check("nomad/client_fs_endpoint.go", "func (f *FileSystem) logs(", "server logs handler")
body = srv[srv.find("func (f *FileSystem) logs("):]
acl_i = body.find("acl.NamespaceCapabilityReadFS, acl.NamespaceCapabilityReadLogs")
deny_i = body.find("handleStreamResultError(structs.ErrPermissionDenied, nil, encoder)", acl_i)
fwd_i = body.find("nodeID := alloc.NodeID")
print(f"     server: read-fs|read-logs check at +{acl_i}, deny(code=nil) at +{deny_i}, client lookup at +{fwd_i}")
if not (0 <= acl_i < deny_i < fwd_i):
    fail("server ACL deny does not precede reaching the client")

# Client side: ACL check returns 403 before logsImpl (which opens files).
cli, _ = check("client/fs_endpoint.go", "func (f *FileSystem) logs(", "client logs handler")
body = cli[cli.find("func (f *FileSystem) logs("):]
acl_i = body.find("acl.NamespaceCapabilityReadLogs")
deny_i = body.find("handleStreamResultError(structs.ErrPermissionDenied, new(int64(http.StatusForbidden)), encoder)", acl_i)
impl_i = body.find("f.logsImpl(")
print(f"     client: read-logs check at +{acl_i}, deny(403) at +{deny_i}, logsImpl at +{impl_i}")
if not (0 <= acl_i < deny_i < impl_i):
    fail("client ACL deny does not precede logsImpl")

# HTTP layer: a stream error with nil Code becomes 500.
check("command/agent/fs_endpoint.go", "code := 500\n\t\t\t\tif err.Code != nil {",
      "nil stream error code maps to HTTP 500")

unit = src(".release/linux/package/usr/lib/systemd/system/nomad.service")
print(f"{'ok  ' if 'User=root' in unit else 'MISS'} packaged nomad.service runs as User=root")
if "User=root" not in unit:
    fail("packaged unit not root")

print("\nRESULT:", "deny is ACL-only, raised before any file is opened" if ok else "risk stands / unclear")
sys.exit(0 if ok else 1)
