"""Shared helpers for the log-views spikes (local docker only, invented data).

OpenObserve Enterprise v1.2.0 runs alone (no OpenFGA: these spikes test
columns, SQL and links, not permissions). Journal files are written by
systemd-journal-remote from export format, so loki.source.journal reads a real
journal file with real _SYSTEMD_UNIT, _HOSTNAME and PRIORITY fields.
"""

import json
import os
import subprocess
import sys
import time

sys.path.insert(0, "/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files")
from common import ROOT, O2_ENT, call, sh, wait_http  # noqa: E402,F401

ALLOY = "grafana/alloy:v1.19.2"
JOURNAL_IMG = "spike-journal-remote:local"
JOURNAL_DOCKERFILE = ("FROM debian:bookworm-slim\nRUN apt-get update -qq && apt-get install -y -qq "
                      "--no-install-recommends systemd-journal-remote >/dev/null && rm -rf /var/lib/apt/lists/*\n")


def cleanup(prefix):
    out = sh("docker", "ps", "-aq", "--filter", f"name=^{prefix}-", check=False).split()
    if out:
        sh("docker", "rm", "-f", *out, check=False)
    sh("docker", "network", "rm", f"{prefix}-net", check=False)


def start_o2(prefix, port, extra_env=None):
    cleanup(prefix)
    net, o2 = f"{prefix}-net", f"{prefix}-o2"
    sh("docker", "network", "create", net)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
           "ZO_LOCAL_MODE": "true", "ZO_LOCAL_MODE_STORAGE": "disk", "ZO_DATA_DIR": "/data/",
           "ZO_TELEMETRY": "false"}
    env.update(extra_env or {})
    args = ["docker", "run", "-d", "--name", o2, "--network", net, "-p", f"{port}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    base = f"http://127.0.0.1:{port}"
    wait_http(f"{base}/healthz", "openobserve", o2)
    time.sleep(3)
    call(base, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    _, b = call(base, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next(t["token"] for t in json.loads(b)["data"] if t.get("name") == "alloy")
    return base, net, o2, token


def write_journal(outdir, entries):
    """entries: dicts of journal fields; writes outdir/remote.journal via systemd-journal-remote."""
    if subprocess.run(["docker", "image", "inspect", JOURNAL_IMG], capture_output=True).returncode:
        subprocess.run(["docker", "build", "-q", "-t", JOURNAL_IMG, "-"], input=JOURNAL_DOCKERFILE,
                       text=True, check=True, capture_output=True)
    os.makedirs(outdir, exist_ok=True)
    export = "".join("".join(f"{k}={v}\n" for k, v in e.items()) + "\n" for e in entries)
    with open(os.path.join(outdir, "in.export"), "w") as f:
        f.write(export)
    sh("docker", "run", "--rm", "-v", f"{outdir}:/j", JOURNAL_IMG, "sh", "-c",
       "mkdir -p /j/journal && /lib/systemd/systemd-journal-remote --output=/j/journal/remote.journal - "
       "< /j/in.export && chmod -R a+rX /j/journal")
    return os.path.join(outdir, "journal")


def rm_tree(path):
    """Removes a scratch tree that root-owned containers wrote into."""
    sh("docker", "run", "--rm", "-v", f"{os.path.dirname(path)}:/w", "alpine:3.20", "rm", "-rf",
       f"/w/{os.path.basename(path)}", check=False)


def start_alloy(name, net, workdir, cfg, token, port, mounts=(), add_host=False):
    os.makedirs(os.path.join(workdir, "etc"), exist_ok=True)
    os.makedirs(os.path.join(workdir, "secrets"), exist_ok=True)
    with open(os.path.join(workdir, "etc", "config.alloy"), "w") as f:
        f.write(cfg)
    with open(os.path.join(workdir, "secrets", "openobserve_token"), "w") as f:
        f.write(token)
    args = ["docker", "run", "-d", "--name", name, "--network", net, "-p", f"{port}:12345",
            "-v", f"{workdir}/etc:/etc/alloy:ro", "-v", f"{workdir}/secrets:/secrets:ro"]
    if add_host:
        args += ["--add-host", "host.docker.internal:host-gateway"]
    for m in mounts:
        args += ["-v", m]
    sh(*args, ALLOY, "run", "/etc/alloy/config.alloy", "--server.http.listen-addr=0.0.0.0:12345",
       "--storage.path=/tmp/alloy", "--disable-reporting")


AUTH = r"""
local.file "openobserve_token" {
  filename  = "/secrets/openobserve_token"
  is_secret = true
}

otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = local.file.openobserve_token.content
}
"""

LEG = r"""
otelcol.receiver.loki "STREAM" {
  output {
    logs = [otelcol.processor.batch.STREAM.input]
  }
}

otelcol.processor.batch "STREAM" {
  timeout = "2s"
  output {
    logs = [otelcol.exporter.otlphttp.STREAM.input]
  }
}

otelcol.exporter.otlphttp "STREAM" {
  client {
    endpoint = "http://O2HOST:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
    headers  = { "stream-name" = "STREAM" }
  }
}
"""


def legs(o2, *streams):
    return AUTH + "".join(LEG.replace("STREAM", s).replace("O2HOST", o2) for s in streams)


def search(base, sql, start_us, end_us, stream_type="logs", size=1000, extra=None):
    body = {"query": {"sql": sql, "start_time": start_us, "end_time": end_us, "from": 0, "size": size}}
    body["query"].update(extra or {})
    s, b = call(base, "POST", f"/api/default/_search?type={stream_type}", ROOT, body)
    try:
        return s, json.loads(b)
    except ValueError:
        return s, {"error": b[:400]}


def schema(base, stream, stream_type="logs"):
    s, b = call(base, "GET", f"/api/default/streams/{stream}/schema?type={stream_type}", ROOT)
    if s != 200:
        return None
    return sorted(f["name"] for f in json.loads(b).get("schema", []))


def wait_count(base, stream, want, start_us, timeout=90, where=""):
    n = None
    for _ in range(timeout // 3):
        s, j = search(base, f'SELECT count(*) AS n FROM "{stream}" {where}', start_us,
                      int(time.time() * 1e6) + 600 * 10**6)
        try:
            n = int(j["hits"][0]["n"])
        except Exception:
            n = None
        if n is not None and n >= want:
            return n
        time.sleep(3)
    return n
