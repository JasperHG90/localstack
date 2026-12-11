"""R1: does o2-ai v1.2.0 have arm64, pull anonymously, and fit on orangepi4a?

Exit 0 only when all three hold. Memory is measured natively on an arm64
docker host (not emulated) under a 1536 MiB cap, with no LLM and no
OpenObserve behind it, so it is the idle floor plus the startup peak.
"""
import json
import subprocess
import sys
import time
import urllib.request

REPO = "openobserve/o2-ai"
TAG = "v1.2.0"
IMAGE = f"ghcr.io/{REPO}:{TAG}"
NAME = "o2ai-r1-spike"
CAP = "1536m"
SSH = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes",
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "LogLevel=ERROR", "raspberry@192.168.2.47"]
INDEX = ("application/vnd.oci.image.index.v1+json,"
         "application/vnd.docker.distribution.manifest.list.v2+json")
MANIFEST = "application/vnd.oci.image.manifest.v1+json"


def get(url, token=None, accept=None, method="GET"):
    req = urllib.request.Request(url, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if accept:
        req.add_header("Accept", accept)
    return urllib.request.urlopen(req, timeout=30)


def registry():
    token = json.load(get(f"https://ghcr.io/token?scope=repository:{REPO}:pull"))["token"]
    index = json.load(get(f"https://ghcr.io/v2/{REPO}/manifests/{TAG}", token, INDEX))
    plats = {m["platform"]["architecture"]: m["digest"] for m in index["manifests"]
             if m.get("platform", {}).get("os") == "linux"}
    print(f"{IMAGE} platforms (anonymous token): {plats}")
    arm = plats.get("arm64")
    if not arm:
        return None, False
    man = json.load(get(f"https://ghcr.io/v2/{REPO}/manifests/{arm}", token, MANIFEST))
    layer = man["layers"][0]["digest"]
    blob = get(f"https://ghcr.io/v2/{REPO}/blobs/{layer}", token, method="HEAD")
    total = sum(l["size"] for l in man["layers"])
    print(f"arm64 digest {arm}, {len(man['layers'])} layers, {total / 2**20:.0f} MiB compressed")
    print(f"anonymous HEAD of first arm64 layer blob: HTTP {blob.status}")
    return arm, blob.status == 200


def mem_mib():
    """Anonymous memory (heap) of the container cgroup; page cache left out."""
    out = subprocess.run(["docker", "exec", NAME, "cat", "/sys/fs/cgroup/memory.stat"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    stat = dict(line.split() for line in out.stdout.splitlines())
    return int(stat["anon"]) / 2**20


def measure(digest):
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", NAME, "--platform", "linux/arm64",
                    "-m", CAP, "--memory-swap", CAP,
                    "--security-opt", "seccomp=unconfined", "--security-opt", "apparmor=unconfined",
                    "-e", "O2_TOOL_API_URL=http://127.0.0.1:5080",
                    "-e", "O2_OPENCODE_GUARD_BANNER_TIMEOUT=300",
                    f"ghcr.io/{REPO}@{digest}"], check=True, capture_output=True)
    start, peak, ready_at, samples = time.time(), 0.0, None, []
    try:
        while time.time() - start < 360:
            time.sleep(5)
            m = mem_mib()
            logs = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
            if m is None:
                print("container stopped; last log lines:")
                print("\n".join((logs.stdout + logs.stderr).splitlines()[-5:]))
                return None, None, None
            peak = max(peak, m)
            if ready_at is None and "Application startup complete" in logs.stdout + logs.stderr:
                ready_at = time.time() - start
            samples.append(m)
            if ready_at and time.time() - start > ready_at + 60:
                break
        idle = sum(samples[-6:]) / len(samples[-6:])
        state = subprocess.run(["docker", "inspect", NAME, "--format",
                                "{{.State.Status}} oom={{.State.OOMKilled}}"],
                               capture_output=True, text=True).stdout.strip()
        print(f"native arm64, cap {CAP}: ready after {ready_at}s, peak anon {peak:.0f} MiB, "
              f"idle anon (last 30 s) {idle:.0f} MiB, state {state}")
        return ready_at, peak, idle
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)


def node_room():
    q = "nomad_client_unallocated_memory"
    out = subprocess.run(SSH + [f"curl -s -G localhost:9090/api/v1/query --data-urlencode 'query={q}'"],
                         capture_output=True, text=True, check=True).stdout
    rows = {r["metric"]["node"]: float(r["value"][1]) for r in json.loads(out)["data"]["result"]}
    for node, mb in sorted(rows.items()):
        print(f"nomad unallocated memory {node}: {mb:.0f} MB")
    q = 'node_memory_MemAvailable_bytes{node="orangepi4a"}'
    out = subprocess.run(SSH + [f"curl -s -G localhost:9090/api/v1/query --data-urlencode 'query={q}'"],
                         capture_output=True, text=True, check=True).stdout
    avail = float(json.loads(out)["data"]["result"][0]["value"][1]) / 2**20
    print(f"orangepi4a OS MemAvailable: {avail:.0f} MiB")
    return rows


digest, anon = registry()
if not digest:
    print("RESULT: no arm64 build")
    sys.exit(1)
ready, peak, idle = measure(digest)
rows = node_room()
room = rows.get("orangepi4a", 0)
need = peak or float("inf")
print(f"orangepi4a has {room:.0f} MB unallocated; agent peak {need:.0f} MiB")
ok = anon and ready is not None and room >= need
print("RESULT:", "fits" if ok else "does not fit on orangepi4a")
sys.exit(0 if ok else 1)
