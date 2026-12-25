"""R3: does Alloy v1.19.2 in a host-network container, reading the host through a read-only
bind of / at /hostfs, report the host's memory, filesystems, interfaces and name, not its
own container's? Then ship over OTLP/HTTP to OpenObserve Enterprise v1.2.0 with an org
ingestion token and count the streams. Local docker only, invented host name.

otelcol.receiver.hostmetrics does not exist in Alloy v1.19.2 (spike openobserve-infra-views/1),
so this measures prometheus.exporter.unix with procfs/sysfs/rootfs under /hostfs, converted
to OTLP by otelcol.receiver.prometheus.

Variants: A = --net=host, no --pid=host (what the Nomad podman job uses today);
B = A plus --pid=host; C = control, default bridge network and no bind.
Exit 0 only when A and B both match host truth.
"""

import base64
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ALLOY = "grafana/alloy:v1.19.2"
O2 = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
ROOT = ("root@example.com", "Complexpass#123")
O2N, O2PORT = "spike-r3-o2", 5193
HOSTNAME_ENV = "invented-node-01"
MOUNTS = ["/", "/var/lib/docker"]
FS_EXCLUDE = ("^(autofs|binfmt_misc|bpf|cgroup2?|configfs|debugfs|devpts|devtmpfs|tmpfs|fusectl|"
              "hugetlbfs|iso9660|mqueue|nsfs|proc|procfs|pstore|rpc_pipefs|securityfs|selinuxfs|"
              "squashfs|sysfs|tracefs)$")
O2BASE = f"http://127.0.0.1:{O2PORT}"
work = Path(tempfile.mkdtemp(prefix="r3-"))
work.chmod(0o755)
results = []


def sh(*a, check=True, timeout=90):
    r = subprocess.run(a, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        sys.exit(f"failed: {a}\n{r.stdout}{r.stderr}")
    return r.stdout


def call(method, path, who=ROOT, body=None):
    req = urllib.request.Request(O2BASE + path, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{who[0]}:{who[1]}".encode()).decode())
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:300]}", flush=True)


def cleanup():
    sh("docker", "rm", "-f", O2N, "spike-r3-A", "spike-r3-B", "spike-r3-C", check=False)


def host_truth():
    script = ("hostname; echo ---; grep MemTotal /proc/meminfo; echo ---; tail -n +3 /proc/net/dev | cut -d: -f1; echo ---; "
              + " ".join(f"df -B1 {m} | tail -1;" for m in MOUNTS))
    out = sh("docker", "run", "--rm", "--privileged", "--pid=host", "--net=host", "alpine:3.20",
             "nsenter", "-t", "1", "-m", "-u", "-n", "-i", "sh", "-c", script)
    name, mem, nets, dfs = out.split("---\n")
    sizes = {}
    for m, line in zip(MOUNTS, dfs.strip().splitlines()):
        sizes[m] = int(line.split()[1])
    return {"hostname": name.strip(), "mem": int(mem.split()[1]) * 1024,
            "nets": sorted(nets.split()), "fs": sizes}


def alloy_config(with_o2):
    exp = ""
    if with_o2:
        exp = """
prometheus.scrape "host" {
  targets         = prometheus.exporter.unix.host.targets
  scrape_interval = "10s"
  forward_to      = [otelcol.receiver.prometheus.host.receiver]
}
otelcol.receiver.prometheus "host" {
  output { metrics = [otelcol.processor.transform.host.input] }
}
otelcol.processor.transform "host" {
  error_mode = "ignore"
  metric_statements {
    context    = "resource"
    statements = [`set(attributes["host.name"], "` + sys.env("NODE_NAME") + `")`]
  }
  output { metrics = [otelcol.exporter.otlphttp.openobserve.input] }
}
otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = sys.env("O2_TOKEN")
}
otelcol.exporter.otlphttp "openobserve" {
  client {
    endpoint = "http://127.0.0.1:%d/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
  }
}
""" % O2PORT
    return """
prometheus.exporter.unix "host" {
  procfs_path = "/hostfs/proc"
  sysfs_path  = "/hostfs/sys"
  rootfs_path = "/hostfs"
  filesystem {
    fs_types_exclude = "%s"
  }
}
""" % FS_EXCLUDE + exp


def run_alloy(variant, args, cfg, port, env=()):
    f = work / f"{variant}.alloy"
    f.write_text(cfg)
    f.chmod(0o644)
    name = f"spike-r3-{variant}"
    cmd = ["docker", "run", "-d", "--name", name, *args, "-v", f"{f}:/c.alloy:ro"]
    for e in env:
        cmd += ["-e", e]
    cmd += [ALLOY, "run", f"--server.http.listen-addr=0.0.0.0:{port}", "/c.alloy"]
    sh(*cmd)
    return name


def scrape(port, variant):
    url = f"http://127.0.0.1:{port}/api/v0/component/prometheus.exporter.unix.host/metrics"
    for _ in range(30):
        try:
            return urllib.request.urlopen(url, timeout=10).read().decode()
        except Exception:
            time.sleep(1)
    print(sh("docker", "logs", f"spike-r3-{variant}", check=False)[-2000:])
    return ""


def parse(body):
    mem = re.search(r"^node_memory_MemTotal_bytes (\S+)", body, re.M)
    fs = {m.group(1): float(m.group(2)) for m in
          re.finditer(r'^node_filesystem_size_bytes\{[^}]*mountpoint="([^"]+)"[^}]*\} (\S+)', body, re.M)}
    nets = sorted(set(re.findall(r'^node_network_receive_bytes_total\{device="([^"]+)"', body, re.M)))
    node = re.search(r'^node_uname_info\{[^}]*nodename="([^"]+)"', body, re.M)
    return {"mem": float(mem.group(1)) if mem else None, "fs": fs, "nets": nets,
            "nodename": node.group(1) if node else None}


def compare(variant, view, truth, expect_match=True):
    print(f"\n== variant {variant} ==")
    print("  mem", view["mem"], "nodename", view["nodename"], "nets", view["nets"])
    print("  fs mountpoints:", len(view["fs"]), {m: view["fs"].get(m) for m in MOUNTS},
          "virtiofs workspace:", view["fs"].get("/home/vscode/workspace"))
    mem_ok = view["mem"] == truth["mem"]
    stable = lambda ns: [n for n in ns if not n.startswith(("veth", "br-"))]
    nets_ok = stable(view["nets"]) == stable(truth["nets"])
    fs_ok = all(m in view["fs"] and abs(view["fs"][m] - truth["fs"][m]) / truth["fs"][m] < 0.01
                for m in MOUNTS)
    name_ok = view["nodename"] == truth["hostname"]
    if expect_match:
        check(f"{variant} MemTotal == host", mem_ok, f"{view['mem']} vs {truth['mem']}")
        check(f"{variant} interfaces (veth*/br-* aside) == host", nets_ok,
              f"{len(view['nets'])} vs {len(truth['nets'])} devices; {stable(view['nets'])}")
        check(f"{variant} fs sizes within 1% of host df", fs_ok, "")
        check(f"{variant} uname nodename == host hostname", name_ok, view["nodename"])
    else:
        print(f"  control matches host? mem={mem_ok} nets={nets_ok} fs={fs_ok} name={name_ok}")


cleanup()

# OpenObserve Enterprise, no OpenFGA, no licence; root mints an org ingestion token.
sh("docker", "run", "-d", "--name", O2N, "-p", f"{O2PORT}:5080",
   "-e", f"ZO_ROOT_USER_EMAIL={ROOT[0]}", "-e", f"ZO_ROOT_USER_PASSWORD={ROOT[1]}",
   "-e", "ZO_DATA_DIR=/data", "-e", "ZO_TELEMETRY=false", O2)
for _ in range(90):
    try:
        if urllib.request.urlopen(O2BASE + "/healthz", timeout=3).status == 200:
            break
    except Exception:
        time.sleep(1)
else:
    print(sh("docker", "logs", O2N, check=False)[-3000:])
    sys.exit("openobserve did not start")
s, b = call("POST", "/api/default/ingestion-tokens", body={"name": "alloy"})
print("mint ingestion token:", s)
token = json.loads(b)["data"]["token"]

hostargs = ["--net=host", "-v", "/:/hostfs:ro"]
run_alloy("A", hostargs, alloy_config(True), 12401,
          env=(f"NODE_NAME={HOSTNAME_ENV}", f"O2_TOKEN={token}"))
run_alloy("B", ["--pid=host", *hostargs], alloy_config(False), 12402)
run_alloy("C", ["-p", "12403:12403"], alloy_config(False).replace("/hostfs/", "/").replace('"/hostfs"', '"/"'),
          12403)
time.sleep(6)
truth = host_truth()
print("host truth (read after the Alloy containers started):", json.dumps(truth))
compare("A (net=host, bind /)", parse(scrape(12401, "A")), truth)
compare("B (net=host, pid=host, bind /)", parse(scrape(12402, "B")), truth)
compare("C control (bridge, no bind)", parse(scrape(12403, "C")), truth, expect_match=False)

print("\n== OpenObserve ==")
time.sleep(25)
s, b = call("GET", "/api/default/streams?type=metrics")
streams = [x["name"] for x in json.loads(b).get("list", [])] if s == 200 else []
print("metrics streams:", s, len(streams), streams[:8])
check("streams created", len(streams) > 0, len(streams))
mem_stream = next((n for n in streams if n.lower() == "node_memory_memtotal_bytes"), "missing")
print("MemTotal stream name in OpenObserve:", mem_stream)
print("streams with upper case letters:", sum(n != n.lower() for n in streams))
now = int(time.time() * 1_000_000)
q = {"query": {"sql": f'SELECT * FROM "{mem_stream}" ORDER BY _timestamp DESC',
               "start_time": now - 600_000_000, "end_time": now + 60_000_000, "size": 1}}
s, b = call("POST", "/api/default/_search?type=metrics", body=q)
if s != 200:
    print("search error:", b[:400])
    q["query"]["sql"] = f'SELECT * FROM "{mem_stream}"'
    s, b = call("POST", "/api/default/_search?type=metrics", body=q)
    print("retry without ORDER BY:", s, b[:200] if s != 200 else "")
hits = json.loads(b).get("hits", []) if s == 200 else []
row = hits[0] if hits else {}
print("MemTotal row:", s, {k: v for k, v in row.items() if k in
                           ("host_name", "value", "service_name", "service_instance_id", "instance", "job")})
print("columns:", sorted(row.keys()))
check("OpenObserve MemTotal == host", row.get("value") == truth["mem"], row.get("value"))
check("OpenObserve host_name from env", row.get("host_name") == HOSTNAME_ENV, row.get("host_name"))
print("alloy A errors:", [l[:200] for l in sh("docker", "logs", "spike-r3-A", check=False).splitlines()
                          if "level=error" in l or "level=warn" in l][-5:])
print("alloy A stderr errors:", [l[:200] for l in subprocess.run(
    ["docker", "logs", "spike-r3-A"], capture_output=True, text=True).stderr.splitlines()
    if "level=error" in l or "level=warn" in l][-5:])
cleanup()
print(f"\n{sum(results)}/{len(results)} checks ok")
sys.exit(0 if all(results) else 1)
