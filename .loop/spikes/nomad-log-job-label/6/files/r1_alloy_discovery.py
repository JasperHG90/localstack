"""R1 spike on radxa-dragon-q6a: does Alloy v1.19.2 discovery.docker, pointed at
root podman 4.9.3's socket, list the nomad-driver-podman extra_labels
(job name and alloc id) of a container created with extra_labels set?

Runs a throwaway Alloy container (host network, UI on 127.0.0.1:12399), reads
the discovery.docker exports from Alloy's HTTP API, then removes the container
and its config file. Exit 0 only if the ov-sync-consumer container shows up
with its job_name and alloc_id labels.
"""

import json
import subprocess
import sys
import time

HOST = "radxa@192.168.2.50"
KEY = "/home/vscode/workspace/.ssh/id_rsa"
NAME = "spike-alloy-r1"
CONF = "/tmp/spike-alloy-r1.alloy"
LABEL = "__meta_docker_container_label_com_hashicorp_nomad_"
CONFIG = 'discovery.docker "podman" {\n  host = "unix:///var/run/docker.sock"\n}\n'


def ssh(cmd, stdin=None, check=True):
    r = subprocess.run(
        ["ssh", "-i", KEY, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", HOST, cmd],
        input=stdin, capture_output=True, text=True, timeout=120,
    )
    if check and r.returncode != 0:
        raise RuntimeError(f"ssh failed ({r.returncode}): {cmd}\n{r.stderr.strip()}")
    return r.stdout


def plain(v):
    """Turn Alloy's typed export values ({type, value}) into plain Python."""
    if isinstance(v, dict) and "type" in v and "value" in v:
        t, val = v["type"], v["value"]
        if t == "array":
            return [plain(x) for x in val or []]
        if t == "object":
            return {e["key"]: plain(e["value"]) for e in val or []}
        return val
    return v


def targets(component):
    for e in component.get("exports") or []:
        if e.get("name") == "targets":
            return plain(e["value"])
    return None


def main():
    ssh(f"tee {CONF} >/dev/null", stdin=CONFIG)
    ok = False
    try:
        print(ssh("podman --version").strip())
        cid = ssh(
            f"sudo podman run -d --rm --name {NAME} --network host"
            f" -v /run/podman/podman.sock:/var/run/docker.sock -v {CONF}:/etc/alloy/spike.alloy:ro"
            " docker.io/grafana/alloy:v1.19.2 run --server.http.listen-addr=127.0.0.1:12399"
            " --storage.path=/tmp/alloy-data /etc/alloy/spike.alloy"
        ).strip()
        print(f"alloy container {cid[:12]} started")
        tg = None
        t0 = time.time()
        while time.time() - t0 < 60:
            time.sleep(5)
            raw = ssh("curl -s http://127.0.0.1:12399/api/v0/web/components/discovery.docker.podman", check=False)
            try:
                tg = targets(json.loads(raw))
            except ValueError:
                tg = None
            if tg:
                break
        if not tg:
            print("no targets exported within 60s; alloy log tail:")
            print(ssh(f"sudo podman logs --tail 20 {NAME} 2>&1", check=False))
            return 1
        print(f"discovery.docker exported {len(tg)} targets after {time.time() - t0:.0f}s")
        labelled = [t for t in tg if t.get(LABEL + "job_name")]
        print(f"targets carrying {LABEL}job_name: {len(labelled)}")
        for t in labelled:
            print("  " + json.dumps({k: v for k, v in sorted(t.items())
                                     if k.startswith(LABEL) or k in ("__meta_docker_container_name", "__meta_docker_container_id")}))
        sample = next((t for t in tg if not t.get(LABEL + "job_name")), None)
        if sample:
            print("example unlabelled target keys:", sorted(k for k in sample if k.startswith("__meta_docker_container")))
        consumer = [t for t in labelled if t.get(LABEL + "job_name") == "ov-sync-consumer"]
        ok = bool(consumer) and all(t.get(LABEL + "alloc_id") for t in consumer)
        print(f"ov-sync-consumer target with job_name and alloc_id: {ok}")
    finally:
        ssh(f"sudo podman rm -f {NAME} >/dev/null 2>&1; rm -f {CONF}", check=False)
        left = ssh(f"sudo podman ps -a --filter name={NAME} -q; ls {CONF} 2>/dev/null", check=False).strip()
        print(f"cleanup: leftover={left!r}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
