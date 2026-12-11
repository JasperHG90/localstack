job "spike-nomad-allocs" {
  datacenters = ["localstack"]
  type        = "batch"
  namespace   = "default"
  reschedule {
    attempts  = 0
    unlimited = false
  }

  group "jetson" {
    constraint {
      attribute = "${attr.unique.hostname}"
      value     = "jetson-orin-nano"
    }
    task "poll" {
      driver = "podman"
      identity {
        env = true
      }
      env {
        NODE_ID = "${node.unique.id}"
      }
      config {
        image   = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        command = "sh"
        args    = ["-c", "python3 /local/check.py"]
      }
      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        data            = <<-EOT
"""Write this node's Nomad allocations as a Prometheus file-SD target file.

Alloy's discovery.file reads the file and loki.enrich copies nomad_job onto
each task log line whose alloc_id matches. The list comes from the Nomad Task
API socket with the task's workload identity, so no token is brokered and the
container runtime is never asked. The file is written to a temporary name and
renamed, so Alloy never reads half of it.
"""

import http.client
import json
import os
import socket
import sys
import time
import urllib.parse

SOCKET = os.path.join(os.environ.get("NOMAD_SECRETS_DIR", "/secrets"), "api.sock")
OUT = os.environ.get("TARGETS_FILE", "/alloc/nomad_allocs.json")
INTERVAL = float(os.environ.get("INTERVAL_SECONDS", "10"))


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=10)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(10)
        self.sock.connect(self.path)


def allocations(node_id: str, token: str) -> list[dict]:
    query = urllib.parse.urlencode({"filter": f'NodeID == "{node_id}"'})
    conn = UnixConnection(SOCKET)
    try:
        conn.request("GET", f"/v1/allocations?{query}", headers={"X-Nomad-Token": token})
        resp = conn.getresponse()
        body = resp.read()
    finally:
        conn.close()
    if resp.status != 200:
        raise RuntimeError(f"GET /v1/allocations: {resp.status} {body[:200]!r}")
    return json.loads(body)


def targets(allocs: list[dict]) -> list[dict]:
    return [
        {"targets": [a["ID"]], "labels": {"alloc_id": a["ID"], "nomad_job": a["JobID"]}}
        for a in sorted(allocs, key=lambda a: a["ID"])
    ]


def write(path: str, data: list[dict]) -> None:
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def main() -> None:
    node_id = os.environ["NODE_ID"]
    token = os.environ["NOMAD_TOKEN"]
    once = "--once" in sys.argv
    while True:
        try:
            write(OUT, targets(allocations(node_id, token)))
        except Exception as exc:  # keep the last good file and try again
            print(f"nomad_alloc_targets: {exc}", file=sys.stderr, flush=True)
            if once:
                raise
        if once:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

EOT
        destination = "local/poll.py"
      }
      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        data            = <<-EOT
import json, resource, subprocess
subprocess.run(["python3", "/local/poll.py", "--once"], check=True)
d = json.load(open("/alloc/nomad_allocs.json"))
jobs = {t["labels"]["nomad_job"] for t in d}
print("targets", len(d), "labelled", sum(bool(t["labels"]["nomad_job"]) for t in d), "distinct_jobs", len(jobs),
      "has_embark", "embark" in jobs, "has_oauth2_proxy", "oauth2-proxy" in jobs, "has_oauth2_proxy_registry_ui", "oauth2-proxy-registry-ui" in jobs,
      "maxrss_kb", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)

EOT
        destination = "local/check.py"
      }
      resources {
        cpu    = 50
        memory = 16
        memory_max = 64
      }
    }
  }


  group "radxa" {
    constraint {
      attribute = "${attr.unique.hostname}"
      value     = "radxa-dragon-q6a"
    }
    task "poll" {
      driver = "podman"
      identity {
        env = true
      }
      env {
        NODE_ID = "${node.unique.id}"
      }
      config {
        image   = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
        command = "sh"
        args    = ["-c", "python3 /local/check.py"]
      }
      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        data            = <<-EOT
"""Write this node's Nomad allocations as a Prometheus file-SD target file.

Alloy's discovery.file reads the file and loki.enrich copies nomad_job onto
each task log line whose alloc_id matches. The list comes from the Nomad Task
API socket with the task's workload identity, so no token is brokered and the
container runtime is never asked. The file is written to a temporary name and
renamed, so Alloy never reads half of it.
"""

import http.client
import json
import os
import socket
import sys
import time
import urllib.parse

SOCKET = os.path.join(os.environ.get("NOMAD_SECRETS_DIR", "/secrets"), "api.sock")
OUT = os.environ.get("TARGETS_FILE", "/alloc/nomad_allocs.json")
INTERVAL = float(os.environ.get("INTERVAL_SECONDS", "10"))


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=10)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(10)
        self.sock.connect(self.path)


def allocations(node_id: str, token: str) -> list[dict]:
    query = urllib.parse.urlencode({"filter": f'NodeID == "{node_id}"'})
    conn = UnixConnection(SOCKET)
    try:
        conn.request("GET", f"/v1/allocations?{query}", headers={"X-Nomad-Token": token})
        resp = conn.getresponse()
        body = resp.read()
    finally:
        conn.close()
    if resp.status != 200:
        raise RuntimeError(f"GET /v1/allocations: {resp.status} {body[:200]!r}")
    return json.loads(body)


def targets(allocs: list[dict]) -> list[dict]:
    return [
        {"targets": [a["ID"]], "labels": {"alloc_id": a["ID"], "nomad_job": a["JobID"]}}
        for a in sorted(allocs, key=lambda a: a["ID"])
    ]


def write(path: str, data: list[dict]) -> None:
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def main() -> None:
    node_id = os.environ["NODE_ID"]
    token = os.environ["NOMAD_TOKEN"]
    once = "--once" in sys.argv
    while True:
        try:
            write(OUT, targets(allocations(node_id, token)))
        except Exception as exc:  # keep the last good file and try again
            print(f"nomad_alloc_targets: {exc}", file=sys.stderr, flush=True)
            if once:
                raise
        if once:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()

EOT
        destination = "local/poll.py"
      }
      template {
        left_delimiter  = "<<<<"
        right_delimiter = ">>>>"
        data            = <<-EOT
import json, resource, subprocess
subprocess.run(["python3", "/local/poll.py", "--once"], check=True)
d = json.load(open("/alloc/nomad_allocs.json"))
jobs = {t["labels"]["nomad_job"] for t in d}
print("targets", len(d), "labelled", sum(bool(t["labels"]["nomad_job"]) for t in d), "distinct_jobs", len(jobs),
      "has_embark", "embark" in jobs, "has_oauth2_proxy", "oauth2-proxy" in jobs, "has_oauth2_proxy_registry_ui", "oauth2-proxy-registry-ui" in jobs,
      "maxrss_kb", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)

EOT
        destination = "local/check.py"
      }
      resources {
        cpu    = 50
        memory = 16
        memory_max = 64
      }
    }
  }

}
