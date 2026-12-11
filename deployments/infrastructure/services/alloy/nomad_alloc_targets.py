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
# After this many failed polls in a row the process exits, so Nomad restarts
# it and the failure shows in the task's events, not only in its stderr.
MAX_FAILURES = int(os.environ.get("MAX_FAILURES", "6"))


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=10)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(10)
        self.sock.connect(self.path)


def allocations(node_id: str, token: str) -> list[dict]:
    query = urllib.parse.urlencode({"filter": f'NodeID == "{node_id}"', "task_states": "false"})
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
    failures = 0
    while True:
        try:
            write(OUT, targets(allocations(node_id, token)))
            failures = 0
        except Exception as exc:  # keep the last good file and try again
            print(f"nomad_alloc_targets: {exc}", file=sys.stderr, flush=True)
            failures += 1
            if once or failures >= MAX_FAILURES:
                raise
        if once:
            return
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
