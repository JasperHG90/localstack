"""Run the poller in python:3.13-alpine (the pinned digest) against a fake Task
API on a Unix socket serving 300 invented allocations of jetson's real stub
size (about 890 bytes each with task_states=false), let it poll several times,
and read its RssAnon and VmHWM from /proc. Docker stands in for the node."""

import json
import subprocess
import sys
import time

IMAGE = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
POLLER = "/home/vscode/workspace.worktrees/nomad-log-job-label/deployments/infrastructure/services/alloy/nomad_alloc_targets.py"
C = "nlj-r13-poller"

SERVER = r'''
import json, socketserver
from http.server import BaseHTTPRequestHandler
allocs = [{"ID": f"{i:08x}-0000-4000-8000-000000000000", "JobID": f"invented-job-{i % 40}",
           "NodeID": "n", "Name": f"invented-job-{i % 40}.group[0]", "Pad": "x" * 780} for i in range(300)]
body = json.dumps(allocs).encode()
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def address_string(self): return "unix"
    def log_message(self, *a): pass
socketserver.UnixStreamServer("/secrets/api.sock", H).serve_forever()
'''


def sh(*args, check=True, stdin=None):
    r = subprocess.run(args, capture_output=True, text=True, input=stdin)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr)
        sys.exit(2)
    return r.stdout


def main() -> int:
    for c in (C, C + "-api"):
        subprocess.run(["docker", "rm", "-f", c], capture_output=True)
    subprocess.run(["docker", "volume", "rm", "-f", C], capture_output=True)
    sh("docker", "volume", "create", C)
    # The fake API runs in its own container, so only the poller counts against the limit.
    sh("docker", "run", "-d", "--name", C + "-api", "-v", f"{C}:/secrets", "--entrypoint", "sh", IMAGE,
       "-c", "sleep 600")
    sh("docker", "exec", "-i", C + "-api", "sh", "-c", "cat > /server.py", stdin=SERVER)
    sh("docker", "exec", "-d", C + "-api", "python3", "/server.py")
    time.sleep(2)
    sh("docker", "run", "-d", "--name", C, "--memory", "16m", "--memory-swap", "16m", "-v", f"{C}:/secrets",
       "-e", "NODE_ID=n", "-e", "NOMAD_TOKEN=t", "-e", "NOMAD_SECRETS_DIR=/secrets",
       "-e", "TARGETS_FILE=/tmp/targets.json", "-e", "INTERVAL_SECONDS=1",
       "--entrypoint", "sh", IMAGE, "-c", "mkdir -p /local && sleep 600")
    sh("docker", "exec", "-i", C, "sh", "-c", "cat > /local/poller.py", stdin=open(POLLER).read())
    sh("docker", "exec", "-d", C, "python3", "/local/poller.py")
    time.sleep(8)
    status = sh("docker", "exec", C, "sh", "-c",
                "for p in /proc/[0-9]*; do [ \"$(tr '\\0' ' ' < $p/cmdline 2>/dev/null)\" = 'python3 /local/poller.py ' ] && cat $p/status; done; true")
    out = sh("docker", "exec", C, "cat", "/tmp/targets.json", check=False)
    oom = sh("docker", "inspect", "-f", "{{.State.OOMKilled}}", C).strip()
    peak = sh("docker", "exec", C, "sh", "-c", "cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo n/a").strip()
    for c in (C, C + "-api"):
        subprocess.run(["docker", "rm", "-f", c], capture_output=True)
    subprocess.run(["docker", "volume", "rm", "-f", C], capture_output=True)
    fields = {k: v.strip() for k, v in (ln.split(":", 1) for ln in status.splitlines() if ":" in ln)}
    n = len(json.loads(out)) if out.strip() else 0
    print(f"targets written: {n}; container limit 16m, no swap, OOMKilled={oom}, cgroup memory.peak={peak}")
    print(f"poller RssAnon={fields.get('RssAnon')} RssFile={fields.get('RssFile')} VmHWM={fields.get('VmHWM')} VmSwap={fields.get('VmSwap')}")
    return 0 if n == 300 else 1


if __name__ == "__main__":
    sys.exit(main())
