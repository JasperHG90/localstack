"""R1: same-name dynamic host volumes on different nodes, claimed by a system job.

Starts three Nomad 2.0.4 agents in docker (n1 server+client, n2 and n3
clients), creates `alloy_data` (mkdir plugin) on n1 and n2 only, runs a
system job asking for `alloy_data`, and checks placement. Exit 0 iff both
volumes coexist and the job runs one alloc on n1 and n2, each claiming the
volume on its own node. n3 shows what happens on a node without the volume.
"""

import json
import subprocess
import sys
import time

IMAGE = "hashicorp/nomad:2.0.4"
NET = "spike-adp-r1"
NODES = ["adp-n1", "adp-n2", "adp-n3"]

SERVER_CFG = """
data_dir = "/nomad/data"
bind_addr = "0.0.0.0"
server { enabled = true
  bootstrap_expect = 1 }
client { enabled = true
  servers = ["adp-n1:4647"] }
plugin "raw_exec" { config { enabled = true } }
"""
CLIENT_CFG = """
data_dir = "/nomad/data"
bind_addr = "0.0.0.0"
client { enabled = true
  servers = ["adp-n1:4647"] }
plugin "raw_exec" { config { enabled = true } }
"""

JOB = """
job "alloy" {
  type = "system"
  group "alloy" {
    volume "alloy_data" {
      type   = "host"
      source = "alloy_data"
    }
    task "alloy" {
      driver = "raw_exec"
      config {
        command = "/bin/sh"
        args    = ["-c", "sleep 3600"]
      }
    }
  }
}
"""


def sh(*args, stdin=None, check=True):
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       stdin=None if stdin is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr, sep="\n")
        raise SystemExit(2)
    return r


def nomad(*args, stdin=None, check=True):
    flags = ["-i"] if stdin is not None else []
    return sh("docker", "exec", *flags, "adp-n1", "nomad", *args, stdin=stdin, check=check)


def nomad_json(path):
    return json.loads(nomad("operator", "api", path).stdout)


def cleanup():
    for n in NODES:
        subprocess.run(["docker", "rm", "-f", n], capture_output=True)
    subprocess.run(["docker", "network", "rm", NET], capture_output=True)


def start(name, cfg):
    sh("docker", "run", "-d", "--name", name, "--hostname", name,
       "--network", NET, "--privileged", "--cgroupns=private", "--entrypoint", "/bin/sh", IMAGE, "-c",
       "mkdir -p /sys/fs/cgroup/init && echo $$ > /sys/fs/cgroup/init/cgroup.procs && "
       f"mkdir -p /etc/nomad && cat > /etc/nomad/a.hcl <<'EOF'\n{cfg}\nEOF\n"
       "exec nomad agent -config=/etc/nomad/a.hcl")


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    start("adp-n1", SERVER_CFG)
    start("adp-n2", CLIENT_CFG)
    start("adp-n3", CLIENT_CFG)

    # docker exec puts its process in the container's root cgroup; polling
    # while the client is still setting up its cgroups makes that setup fail.
    time.sleep(20)
    nodes = {}
    for _ in range(60):
        r = nomad("operator", "api", "/v1/nodes", check=False)
        if r.returncode == 0 and r.stdout.strip().startswith("["):
            nodes = {n["Name"]: n["ID"] for n in json.loads(r.stdout)
                     if n["Status"] == "ready"}
            if len(nodes) == 3:
                break
        time.sleep(2)
    print("nomad version:", nomad("version").stdout.strip())
    print("ready nodes:", sorted(nodes))
    if len(nodes) != 3:
        print(sh("docker", "logs", "adp-n2", check=False).stderr[-2000:])
        return 2

    vol_ids = {}
    for name in ("adp-n1", "adp-n2"):
        spec = f'''
name      = "alloy_data"
type      = "host"
plugin_id = "mkdir"
node_id   = "{nodes[name]}"
capability {{
  access_mode     = "single-node-writer"
  attachment_mode = "file-system"
}}
'''
        sh("docker", "exec", "-i", "adp-n1", "sh", "-c",
           f"cat > /tmp/{name}.vol.hcl", stdin=spec)
        r = nomad("volume", "create", f"/tmp/{name}.vol.hcl", check=False)
        print(f"volume create on {name}: rc={r.returncode}\n{r.stdout}{r.stderr}")
        if r.returncode != 0:
            return 1

    vols = nomad_json("/v1/volumes?type=host")
    print("volumes:", json.dumps([{k: v.get(k) for k in ("ID", "Name", "NodeID", "State", "HostPath")} for v in vols], indent=1))
    for v in vols:
        vol_ids[v["NodeID"]] = v["ID"]
    for n in ("adp-n1", "adp-n2"):
        r = sh("docker", "exec", n, "sh", "-c", "ls -ld /nomad/data/host_volumes/* 2>&1", check=False)
        print(f"host dir on {n}: {r.stdout.strip()}")

    sh("docker", "exec", "-i", "adp-n1", "sh", "-c", "cat > /tmp/alloy.nomad.hcl", stdin=JOB)
    r = nomad("job", "run", "-detach", "/tmp/alloy.nomad.hcl", check=False)
    print(f"job run: rc={r.returncode}\n{r.stdout}{r.stderr}")
    time.sleep(15)
    print(nomad("job", "status", "alloy", check=False).stdout)

    allocs = nomad_json("/v1/job/alloy/allocations")
    id_to_name = {v: k for k, v in nodes.items()}
    placed = {}
    for a in allocs:
        full = nomad_json(f"/v1/allocation/{a['ID']}")
        node = id_to_name.get(a["NodeID"], a["NodeID"])
        hv = full.get("HostVolumeIDs")
        print(f"alloc on {node}: client={a['ClientStatus']}")
        placed[node] = (a["ClientStatus"], hv or [])

    evals = nomad_json("/v1/job/alloy/evaluations")
    for e in evals:
        print("eval", e["Status"], "FailedTGAllocs:", json.dumps(e.get("FailedTGAllocs")))
    claims = {}
    vols = nomad_json("/v1/volumes?type=host")
    for v in vols:
        full = nomad_json(f"/v1/volume/host/{v['ID']}")
        owners = [id_to_name.get(x["NodeID"], "?") for x in (full.get("Allocations") or [])]
        claims[id_to_name.get(v["NodeID"])] = owners
        print("volume on", id_to_name.get(v["NodeID"]), "claimed by allocs on:", owners)

    ok = len(vols) == 2 and "adp-n3" not in placed
    for n in ("adp-n1", "adp-n2"):
        ok = ok and placed.get(n, (None,))[0] == "running" and claims.get(n) == [n]

    # Side probe, not part of the verdict: a volume offering only
    # single-node-single-writer, asked for by a volume block with no access_mode.
    spec = f'''
name      = "probe_snsw"
type      = "host"
plugin_id = "mkdir"
node_id   = "{nodes['adp-n1']}"
capability {{
  access_mode     = "single-node-single-writer"
  attachment_mode = "file-system"
}}
'''
    sh("docker", "exec", "-i", "adp-n1", "sh", "-c", "cat > /tmp/probe.vol.hcl", stdin=spec)
    nomad("volume", "create", "/tmp/probe.vol.hcl", check=False)
    probe = JOB.replace('job "alloy"', 'job "probe"').replace('source = "alloy_data"', 'source = "probe_snsw"')
    sh("docker", "exec", "-i", "adp-n1", "sh", "-c", "cat > /tmp/probe.nomad.hcl", stdin=probe)
    nomad("job", "run", "-detach", "/tmp/probe.nomad.hcl", check=False)
    time.sleep(8)
    pallocs = nomad_json("/v1/job/probe/allocations")
    pevals = nomad_json("/v1/job/probe/evaluations")
    print("probe (single-node-single-writer volume, no access_mode in job): allocs =", len(pallocs),
          "filtered =", [e.get("FailedTGAllocs", {}) and e["FailedTGAllocs"]["alloy"]["ConstraintFiltered"] for e in pevals if e.get("FailedTGAllocs")])

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        cleanup()
    sys.exit(rc)
