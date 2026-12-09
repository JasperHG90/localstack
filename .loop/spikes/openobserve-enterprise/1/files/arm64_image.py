"""Risk 1: does OpenObserve Enterprise v1.2.0 have a linux/arm64 image that starts?

Exits 0 only when the manifest lists linux/arm64, the image runs natively on
this arm64 host, /healthz answers 200 and /config reports build_type enterprise.
"""

import json
import platform
import subprocess
import sys
import time
import urllib.request

IMAGE = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
NAME = "spike-o2ent-arm64"
PORT = 5191


def sh(*args, check=True):
    return subprocess.run(args, capture_output=True, text=True, check=check).stdout


def get(path):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=3) as r:
            return r.status, r.read().decode()
    except Exception as e:  # connection refused while starting
        return None, str(e)


print("host machine:", platform.machine())
manifest = json.loads(sh("docker", "manifest", "inspect", IMAGE))
platforms = [
    f'{m["platform"]["os"]}/{m["platform"]["architecture"]} {m["digest"]}'
    for m in manifest.get("manifests", [])
    if m["platform"]["os"] != "unknown"
]
print("manifest platforms:", *platforms, sep="\n  ")
has_arm64 = any(p.startswith("linux/arm64") for p in platforms)

sh("docker", "pull", "--platform", "linux/arm64", IMAGE)
print("image:", sh("docker", "image", "inspect", IMAGE, "--format",
                   "{{.Architecture}} {{index .RepoDigests 0}}").strip())

sh("docker", "rm", "-f", NAME, check=False)
sh("docker", "run", "-d", "--name", NAME, "--platform", "linux/arm64",
   "-p", f"{PORT}:5080",
   "-e", "ZO_ROOT_USER_EMAIL=root@example.com",
   "-e", "ZO_ROOT_USER_PASSWORD=Complexpass#123",
   "-e", "ZO_DATA_DIR=/data", IMAGE)
try:
    status = None
    for _ in range(60):
        status, _ = get("/healthz")
        if status == 200:
            break
        time.sleep(1)
    print("healthz:", status)
    _, cfg = get("/config")
    print("config:", cfg)
    build = json.loads(cfg).get("build_type") if status == 200 else None
    r = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
    logs = r.stdout + r.stderr
    starts = [l for l in logs.splitlines() if "Starting OpenObserve" in l]
    print("log:", *starts)
    panics = [l for l in logs.splitlines() if "panicked" in l]
    print("panics:", len(panics))
finally:
    sh("docker", "rm", "-f", NAME, check=False)

ok = has_arm64 and status == 200 and build == "enterprise" and not panics
print("RESULT:", "arm64 enterprise image runs" if ok else "risk holds")
sys.exit(0 if ok else 1)
