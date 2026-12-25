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
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    sh("docker", "run", "-d", "--name", C, "--memory", "16m", "-e", "NODE_ID=n", "-e", "NOMAD_TOKEN=t",
       "-e", "NOMAD_SECRETS_DIR=/secrets", "-e", "TARGETS_FILE=/tmp/targets.json", "-e", "INTERVAL_SECONDS=1",
       "--entrypoint", "sh", IMAGE, "-c", "mkdir -p /secrets /local && sleep 600")
    sh("docker", "exec", "-i", C, "sh", "-c", "cat > /local/server.py", stdin=SERVER)
    sh("docker", "exec", "-i", C, "sh", "-c", "cat > /local/poller.py", stdin=open(POLLER).read())
    sh("docker", "exec", "-d", C, "python3", "/local/server.py")
    time.sleep(2)
    sh("docker", "exec", "-d", C, "python3", "/local/poller.py")
    time.sleep(8)
    status = sh("docker", "exec", C, "sh", "-c",
                "for p in /proc/[0-9]*; do grep -q poller.py $p/cmdline 2>/dev/null && cat $p/status; done")
    out = sh("docker", "exec", C, "cat", "/tmp/targets.json")
    oom = sh("docker", "inspect", "-f", "{{.State.OOMKilled}}", C).strip()
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    fields = {k: v.strip() for k, v in (ln.split(":", 1) for ln in status.splitlines() if ":" in ln)}
    print(f"targets written: {len(json.loads(out))}; container limit 16m, OOMKilled={oom}")
    print(f"poller RssAnon={fields.get('RssAnon')} RssFile={fields.get('RssFile')} VmHWM={fields.get('VmHWM')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
