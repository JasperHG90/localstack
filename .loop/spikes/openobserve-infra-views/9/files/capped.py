"""Hard-cap rerun of spike 8 (cap MiB in argv[1], default 128): docker --memory=CAP --memory-swap=CAP,
GOMEMLIMIT=100MiB, memory_limiter first in the pipeline. Also requires OOMKilled false, RestartCount 0,
same pid throughout, and no memory_limiter refusals.
Original: R3/R4/R5: the OpenTelemetry Collector contrib image (pinned by index digest), hostmetrics
only, default image user, host network, / bound read-only at /hostfs as root_path. Does it
report the host, ship exactly six metrics streams to OpenObserve Enterprise v1.2.0 over OTLP/HTTP
with an org ingestion token, and appear in the Hosts page list query? Also: both arches in the
index, and the collector's RSS over >= 10 minutes. Local docker (no podman here), invented host
name. Exit 0 only when every check passes.
"""

import base64
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = "ghcr.io/open-telemetry/opentelemetry-collector-releases/opentelemetry-collector-contrib"
TAG = "0.166.0"
DIGEST = "sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f"
IMAGE = f"{REPO}:{TAG}@{DIGEST}"
O2 = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
ROOT = ("root@example.com", "Complexpass#123")
O2N, O2PORT, COL = "spike-cap-o2", 5195, "spike-cap-otel"
NODE = "invented-node-02"
MOUNTS = ["/", "/var/lib/docker"]
RSS_MINUTES = 10.5
EXPECTED = sorted(["system_cpu_time", "system_cpu_load_average_15m", "system_memory_usage",
                   "system_memory_utilization", "system_filesystem_usage", "system_network_io"])
O2BASE = f"http://127.0.0.1:{O2PORT}"
results = []
CAP = int(sys.argv[1]) if len(sys.argv) > 1 else 128

CONFIG = """\
extensions:
  basic_auth/openobserve:
    client_auth:
      username: alloy
      password: ${env:O2_TOKEN}

receivers:
  host_metrics:
    root_path: /hostfs
    collection_interval: 30s
    scrapers:
      cpu:
        metrics:
          system.cpu.time: {enabled: true}
          system.cpu.utilization: {enabled: false}
          system.cpu.frequency: {enabled: false}
          system.cpu.logical.count: {enabled: false}
          system.cpu.physical.count: {enabled: false}
      load:
        metrics:
          system.cpu.load_average.1m: {enabled: false}
          system.cpu.load_average.5m: {enabled: false}
          system.cpu.load_average.15m: {enabled: true}
      memory:
        metrics:
          system.memory.usage: {enabled: true}
          system.memory.utilization: {enabled: true}
          system.memory.limit: {enabled: false}
          system.memory.page_size: {enabled: false}
          system.linux.memory.available: {enabled: false}
          system.linux.memory.dirty: {enabled: false}
      filesystem:
        include_virtual_filesystems: true
        exclude_mount_points:
          match_type: regexp
          mount_points: ["^/run/.+", "^/var/lib/(docker|containers)/.+"]
        exclude_fs_types:
          match_type: strict
          fs_types: [autofs, binfmt_misc, bpf, cgroup, cgroup2, configfs, debugfs, devpts,
                     devtmpfs, fusectl, hugetlbfs, iso9660, mqueue, nsfs, proc, procfs, pstore,
                     rpc_pipefs, securityfs, selinuxfs, squashfs, sysfs, tracefs, tmpfs]
        metrics:
          system.filesystem.usage: {enabled: true}
          system.filesystem.inodes.usage: {enabled: false}
          system.filesystem.utilization: {enabled: false}
      network:
        metrics:
          system.network.io: {enabled: true}
          system.network.connections: {enabled: false}
          system.network.dropped: {enabled: false}
          system.network.errors: {enabled: false}
          system.network.packets: {enabled: false}
          system.network.conntrack.count: {enabled: false}
          system.network.conntrack.max: {enabled: false}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 100
    spike_limit_mib: 20
  resource/host:
    attributes:
      - {key: host.name, value: "${env:NODE_NAME}", action: upsert}
      - {key: os.type, value: linux, action: upsert}
  batch: {}

exporters:
  otlp_http/openobserve:
    endpoint: http://127.0.0.1:%d/api/default
    auth:
      authenticator: basic_auth/openobserve

service:
  extensions: [basic_auth/openobserve]
  telemetry:
    metrics:
      level: none
  pipelines:
    metrics:
      receivers: [host_metrics]
      processors: [memory_limiter, resource/host, batch]
      exporters: [otlp_http/openobserve]
""" % O2PORT


def sh(*a, check=True, timeout=120):
    r = subprocess.run(a, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        sys.exit(f"failed: {a}\n{r.stdout}{r.stderr}")
    return r.stdout


def call(method, path, body=None):
    req = urllib.request.Request(O2BASE + path, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{ROOT[0]}:{ROOT[1]}".encode()).decode())
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def promql(q):
    s, b = call("GET", "/api/default/prometheus/api/v1/query?"
                + urllib.parse.urlencode({"query": q, "time": int(time.time())}))
    return json.loads(b).get("data", {}).get("result", []) if s == 200 else (print("promql error", s, b[:300]) or [])


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:400]}", flush=True)


def logs(name):
    r = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
    return r.stdout + r.stderr


def cleanup():
    sh("docker", "rm", "-f", O2N, COL, check=False)


def arches():
    out = sh("docker", "buildx", "imagetools", "inspect", f"{REPO}:{TAG}")
    digest = re.search(r"^Digest:\s+(\S+)", out, re.M).group(1)
    plats = re.findall(r"Platform:\s+(\S+)", out)
    return digest, plats


def host_truth():
    script = ("grep MemTotal /proc/meminfo; echo ---; tail -n +3 /proc/net/dev | cut -d: -f1; echo ---; "
              + " ".join(f"df -B1 {m} | tail -1;" for m in MOUNTS))
    out = sh("docker", "run", "--rm", "--privileged", "--pid=host", "--net=host", "alpine:3.20",
             "nsenter", "-t", "1", "-m", "-u", "-n", "-i", "sh", "-c", script)
    mem, nets, dfs = out.split("---\n")
    return {"mem": int(mem.split()[1]) * 1024, "nets": sorted(nets.split()),
            "fs": {m: int(l.split()[1]) for m, l in zip(MOUNTS, dfs.strip().splitlines())}}


def rss(pid):
    st = Path(f"/proc/{pid}/status").read_text()
    kb = lambda k: int(re.search(rf"^{k}:\s+(\d+)", st, re.M).group(1))
    return kb("VmRSS"), kb("VmHWM")


cleanup()
digest, plats = arches()
print("index digest", digest, "platforms", plats)
check("index digest is the pinned one", digest == DIGEST, digest)
check("index lists linux/amd64 and linux/arm64", {"linux/amd64", "linux/arm64"} <= set(plats), plats)

# The docker host's disk was full during spike 5: keep O2's data in tmpfs and cap logs.
sh("docker", "run", "-d", "--name", O2N, "-p", f"{O2PORT}:5080", "--tmpfs", "/data:size=768m",
   "--log-opt", "max-size=2m", "--log-opt", "max-file=1",
   "-e", f"ZO_ROOT_USER_EMAIL={ROOT[0]}", "-e", f"ZO_ROOT_USER_PASSWORD={ROOT[1]}",
   "-e", "ZO_DATA_DIR=/data", "-e", "ZO_TELEMETRY=false", O2)
for _ in range(90):
    try:
        if urllib.request.urlopen(O2BASE + "/healthz", timeout=3).status == 200:
            break
    except Exception:
        time.sleep(1)
else:
    print(logs(O2N)[-3000:])
    sys.exit("openobserve did not start")
s, b = call("POST", "/api/default/ingestion-tokens", body={"name": "alloy"})
token = json.loads(b)["data"]["token"]
print("mint ingestion token:", s, token[:5] + "...")

work = Path(tempfile.mkdtemp(prefix="q-"))
work.chmod(0o755)
cfg = work / "config.yaml"
cfg.write_text(CONFIG)
cfg.chmod(0o644)
sh("docker", "run", "-d", "--name", COL, "--net=host",
   f"--memory={CAP}m", f"--memory-swap={CAP}m", "--restart=on-failure", "-e", "GOMEMLIMIT=100MiB", "-v", "/:/hostfs:ro",
   "--log-opt", "max-size=2m", "--log-opt", "max-file=1",
   "-v", f"{cfg}:/etc/otelcol-contrib/config.yaml:ro",
   "-e", f"NODE_NAME={NODE}", "-e", f"O2_TOKEN={token}", IMAGE)
pid = int(sh("docker", "inspect", "-f", "{{.State.Pid}}", COL).strip())
print("collector user:", sh("docker", "inspect", "-f", "{{.Config.User}}", COL).strip(), "pid", pid)
print("process uid line:", [l for l in Path(f"/proc/{pid}/status").read_text().splitlines() if l.startswith("Uid")])

samples = []
pid_changed = False
t0 = time.time()
while time.time() - t0 < RSS_MINUTES * 60:
    if sh("docker", "inspect", "-f", "{{.State.Running}}", COL).strip() != "true":
        print(logs(COL)[-3000:])
        sys.exit("collector exited")
    now_pid = int(sh("docker", "inspect", "-f", "{{.State.Pid}}", COL).strip())
    if now_pid != pid:
        print("collector pid changed", pid, "->", now_pid)
        pid = now_pid
        pid_changed = True
    try:
        samples.append((round(time.time() - t0), *rss(pid)))
    except Exception as e:
        print("rss read failed", e)
    time.sleep(30)
print("rss samples (s, VmRSS kB, VmHWM kB):", samples)
steady = [r for t, r, _ in samples if t >= 120]
st = json.loads(sh("docker", "inspect", "-f", "{{json .State}}", COL))
rc = sh("docker", "inspect", "-f", "{{.RestartCount}}", COL).strip()
hc = sh("docker", "inspect", "-f", "{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}", COL).strip()
envs = [e for e in json.loads(sh("docker", "inspect", "-f", "{{json .Config.Env}}", COL)) if e.startswith("GOMEMLIMIT")]
print("cap", CAP, "MiB; HostConfig Memory/MemorySwap:", hc, envs, "State:", {k: st[k] for k in ("Status", "OOMKilled", "ExitCode", "StartedAt")}, "RestartCount", rc)
print("docker stats:", sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", COL).strip())
check("hard cap applied", hc == f"{CAP*1048576} {CAP*1048576}" and envs == ["GOMEMLIMIT=100MiB"], (hc, envs))
check("no OOM kill, no restart, same pid", st["OOMKilled"] is False and rc == "0" and not pid_changed and st["Running"], (st["OOMKilled"], rc, pid_changed))
check("collector ran >= 10 min", samples[-1][0] >= 600, samples[-1][0])
print(f"RSS steady (after 2 min) min/median/max MiB: {min(steady)/1024:.1f} / "
      f"{sorted(steady)[len(steady)//2]/1024:.1f} / {max(steady)/1024:.1f}; peak VmHWM MiB: {samples[-1][2]/1024:.1f}")

truth = host_truth()
print("host truth:", json.dumps(truth))

s, b = call("GET", "/api/default/streams?type=metrics")
streams = sorted(x["name"] for x in json.loads(b).get("list", [])) if s == 200 else []
print("metrics streams:", len(streams), streams)
check("exactly the six expected metrics streams", streams == EXPECTED, streams)
s, b = call("GET", "/api/default/streams")
print("all streams of any type:", [(x["name"], x.get("stream_type")) for x in json.loads(b).get("list", [])] if s == 200 else b[:200])

# The Hosts page (v1.2.0 hostsQueries chunk) runs instant queries system_memory_utilization{F} and
# system_memory_usage{F}; its memory % is utilization{state=used}*100 and its total is the median
# over states of usage/utilization. /proc/meminfo is the same kernel's (containers share it).
F = 'instrumentation_library_name!~".*instrumentation.system_metrics.*"'
t_q = time.time()
util = {r["metric"].get("state"): float(r["value"][1]) for r in promql(f"system_memory_utilization{{{F}}}")
        if r["metric"].get("host_name") == NODE}
usage = {r["metric"].get("state"): float(r["value"][1]) for r in promql(f"system_memory_usage{{{F}}}")
         if r["metric"].get("host_name") == NODE}
mi = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in Path("/proc/meminfo").read_text().splitlines()}
print(f"meminfo snapshot {time.time() - t_q:.1f}s after the page queries (collection interval 30s)")
page_pct = util["used"] * 100 if "used" in util else None
ratios = sorted(usage[k] / util[k] for k in util if util[k] > 0 and k in usage)
page_total = (ratios[len(ratios) // 2] if len(ratios) % 2 else (ratios[len(ratios) // 2 - 1] + ratios[len(ratios) // 2]) / 2) if ratios else None
T = mi["MemTotal"]
host_avail = (T - mi["MemAvailable"]) / T * 100
host_classic = (T - mi["MemFree"] - mi["Buffers"] - mi["Cached"] - mi["SReclaimable"]) / T * 100
print("utilization by state:", util)
print("usage by state:", usage)
print(f"page memory %: {page_pct}; page total bytes: {page_total} vs MemTotal {T}")
print(f"host used% (Total-Available)/Total = {host_avail:.2f}; (Total-Free-Buffers-Cached-SReclaimable)/Total = {host_classic:.2f}")
check("Hosts page memory % within 3 points of host used% (either formula)",
      page_pct is not None and min(abs(page_pct - host_avail), abs(page_pct - host_classic)) <= 3,
      f"page {page_pct} vs available-based {host_avail:.2f}, classic {host_classic:.2f}")

fs = {r["metric"].get("mountpoint"): float(r["value"][1])
      for r in promql("sum by (mountpoint)(last_over_time(system_filesystem_usage[2m]))")}
print("filesystem mountpoints:", len(fs), sorted(fs))
check("filesystem size of / and /var/lib/docker within 1% of host df",
      all(m in fs and abs(fs[m] - truth["fs"][m]) / truth["fs"][m] < 0.01 for m in MOUNTS),
      {m: (fs.get(m), truth["fs"][m]) for m in MOUNTS})

nets = sorted({r["metric"].get("device") for r in promql("last_over_time(system_network_io[2m])")})
stable = lambda ns: [n for n in ns if not n.startswith(("veth", "br-"))]
check("network interfaces (veth*/br-* aside) == host", stable(nets) == stable(truth["nets"]),
      f"{stable(nets)} vs {stable(truth['nets'])}")

hosts = promql("count by (host_name, os_type, k8s_node_name)(last_over_time(system_cpu_load_average_15m[10m]))")
print("Hosts list query:", [(r["metric"], r["value"]) for r in hosts])
check("Hosts list returns the host with os_type=linux",
      any(r["metric"].get("host_name") == NODE and r["metric"].get("os_type") == "linux" for r in hosts), hosts)
s, b = call("GET", "/api/default/streams/system_cpu_load_average_15m/schema?type=metrics")
print("load stream columns:", sorted(f["name"] for f in json.loads(b).get("schema", [])) if s == 200 else b[:200])

col_logs = logs(COL).splitlines()
bad = [l[:300] for l in col_logs if re.search(r'"?level"?[=:]\s*"?(error|warn)', l, re.I) or "\terror\t" in l or "\twarn\t" in l]
print("collector warn/error lines:", len(bad), *bad[-10:], sep="\n  ")
check("no scraper or exporter errors in collector log", not bad, len(bad))
refused = [l[:300] for l in col_logs if re.search(r"memory_limiter|soft limit|hard limit|refus", l, re.I)]
print("memory_limiter lines:", len(refused), *refused[-10:], sep="\n  ")
check("memory_limiter never refused data", not any(re.search(r"above|refus|dropp", l, re.I) for l in refused), len(refused))
cleanup()
print(f"\n{sum(results)}/{len(results)} checks ok")
sys.exit(0 if all(results) else 1)
