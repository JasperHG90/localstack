"""Alloy v1.19.2 with the openobserve-logs plan's OpenObserve leg (local docker only).

Two loki.source.file sources stand in for the alloc files and journald. Each
feeds otelcol.receiver.loki -> otelcol.processor.batch (timeout 5s) ->
otelcol.exporter.otlphttp with the stream-name header, retry_on_failure
max_elapsed_time 15m, sending_queue queue_size 1000 and otelcol.auth.basic
with the o2oi_ token read from a file. The log directories are bind mounts
the spike writes into from the host.
"""

import os
import re
import subprocess
import urllib.request

from common import sh

ALLOY = "grafana/alloy:v1.19.2"

CONFIG = r"""
local.file "openobserve_token" {
  filename  = "/secrets/openobserve_token"
  is_secret = true
}

otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = local.file.openobserve_token.content
}

local.file_match "nomad_alloc" {
  path_targets = [{
    __path__ = "/nomad/alloc/*/alloc/logs/*.std*.[0-9]*",
    job      = "nomad",
    host     = "HOST",
  }]
}

discovery.relabel "nomad_alloc" {
  targets = local.file_match.nomad_alloc.targets
  rule {
    source_labels = ["__path__"]
    regex         = "/nomad/alloc/([^/]+)/alloc/logs/[^.]+\\.std(?:out|err)\\.[0-9]+"
    target_label  = "alloc_id"
    replacement   = "$1"
  }
  rule {
    source_labels = ["__path__"]
    regex         = "/nomad/alloc/[^/]+/alloc/logs/([^.]+)\\.std(?:out|err)\\.[0-9]+"
    target_label  = "task"
    replacement   = "$1"
  }
  rule {
    source_labels = ["__path__"]
    regex         = "/nomad/alloc/[^/]+/alloc/logs/[^.]+\\.(std(?:out|err))\\.[0-9]+"
    target_label  = "stream"
    replacement   = "$1"
  }
}

loki.source.file "nomad_alloc" {
  targets    = discovery.relabel.nomad_alloc.output
  forward_to = [otelcol.receiver.loki.nomad.receiver]
}

local.file_match "journal" {
  path_targets = [{
    __path__ = "/var/log/fakejournal/*.log",
    job      = "journald",
    host     = "HOST",
    unit     = "fake-unit.service",
    nodename = "HOST",
    level    = "info",
  }]
}

loki.source.file "journal" {
  targets    = local.file_match.journal.targets
  forward_to = [otelcol.receiver.loki.journal.receiver]
}
"""

LEG = r"""
otelcol.receiver.loki "STREAM" {
  output {
    logs = [otelcol.processor.batch.STREAM.input]
  }
}

otelcol.processor.batch "STREAM" {
  timeout = "5s"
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
  retry_on_failure {
    max_elapsed_time = "15m"
  }
  sending_queue {
    queue_size = 1000
  }
}
"""


def config(host, o2host):
    legs = "".join(LEG.replace("STREAM", s) for s in ("nomad", "journal"))
    return (CONFIG + legs).replace("O2HOST", o2host).replace("HOST", host)


def start(name, net, workdir, host, o2host, token, port):
    """Writes config/token/log dirs under workdir, starts Alloy, returns (nomad_dir, journal_dir)."""
    for d in ("etc", "secrets", "nomad", "journal"):
        os.makedirs(os.path.join(workdir, d), exist_ok=True)
    with open(os.path.join(workdir, "etc", "config.alloy"), "w") as f:
        f.write(config(host, o2host))
    with open(os.path.join(workdir, "secrets", "openobserve_token"), "w") as f:
        f.write(token)
    sh("docker", "rm", "-f", name, check=False)
    sh("docker", "run", "-d", "--name", name, "--network", net, "-p", f"{port}:12345",
       "-v", f"{workdir}/etc:/etc/alloy:ro", "-v", f"{workdir}/secrets:/secrets:ro",
       "-v", f"{workdir}/nomad:/nomad/alloc", "-v", f"{workdir}/journal:/var/log/fakejournal",
       ALLOY, "run", "/etc/alloy/config.alloy", "--server.http.listen-addr=0.0.0.0:12345",
       "--storage.path=/tmp/alloy")
    return os.path.join(workdir, "nomad"), os.path.join(workdir, "journal")


def metrics(port):
    """Sums of the exporter and batch counters Alloy exposes on /metrics."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=5) as r:
            text = r.read().decode()
    except Exception:
        return {}
    want = {"otelcol_exporter_sent_log_records_total": "sent",
            "otelcol_exporter_send_failed_log_records_total": "send_failed",
            "otelcol_exporter_enqueue_failed_log_records_total": "enqueue_failed",
            "otelcol_processor_batch_batch_send_size_count": "batches",
            "otelcol_exporter_queue_size": "queue"}
    out = {}
    for line in text.splitlines():
        m = re.match(r"^([a-z_]+)(\{[^}]*\})? ([0-9.eE+-]+)$", line)
        if m and m.group(1) in want:
            out[want[m.group(1)]] = out.get(want[m.group(1)], 0) + float(m.group(3))
    return out


def alloy_mem_mib(name):
    s = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name],
                       capture_output=True, text=True).stdout.split("/")[0].strip()
    for u, m in {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}.items():
        if s.endswith(u):
            try:
                return float(s[:-len(u)]) * m
            except ValueError:
                return None
    return None


def logs_tail(name, keys, n=5):
    out = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
    lines = [l[:260] for l in (out.stdout + out.stderr).splitlines() if any(k in l for k in keys)]
    print(f"  {name} log lines matching {keys}: {len(lines)}", *lines[-n:], sep="\n    ", flush=True)
