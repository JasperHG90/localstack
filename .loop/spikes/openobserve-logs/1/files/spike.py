"""openobserve-logs R1, local docker only, invented data.

Can Alloy v1.19.2 deliver Loki-pipeline entries (loki.source.file, two sources)
to OpenObserve Enterprise v1.2.0 with an o2oi_ org ingestion token, each source
in its own stream (nomad, journal), labels as columns, body intact? Tried:
  otel : otelcol.receiver.loki -> otelcol.exporter.otlphttp + stream-name header
  lokiw: loki.write to /api/default/loki/api/v1/push + basic_auth + stream-name header
Both also fan out to a second loki.write (a sink Alloy with loki.source.api ->
loki.echo); the sink is checked while OpenObserve answers 401 and while stopped.
Exits 0 iff at least one path lands both streams with the token and label columns.
"""

import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, "/home/vscode/workspace/.loop/spikes/openobserve-enterprise/6/files")
from common import O2_ENT, ROOT, call, sh, start_pg_fga, wait_http  # noqa: E402

NET, PGN, FGAN, O2N, SINKN = "spl-net", "spl-pg", "spl-fga", "spl-o2", "spl-sink"
PORT, FGA_PORT = 15431, 18431
BASE = f"http://127.0.0.1:{PORT}"
ALLOY = "grafana/alloy:v1.19.2"
TAG = os.urandom(3).hex()
ALLOC = "3f2a9c1e-0000-4b7d-9e11-5a6b7c8d9e0f"
VARIANTS = ["otel", "lokiw"]
WORK = tempfile.mkdtemp(prefix="spl-")
summary = {}

COMMON = r"""
local.file "openobserve_token" {
  filename  = "/secrets/openobserve_token"
  is_secret = true
}

loki.write "sink" {
  endpoint {
    url = "http://spl-sink:3100/loki/api/v1/push"
  }
}

local.file_match "nomad_alloc" {
  path_targets = [{
    __path__ = "/nomad/alloc/*/alloc/logs/*.std*.[0-9]*",
    job      = "nomad",
    host     = "node-a",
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
  forward_to = [loki.write.sink.receiver, LEG_NOMAD]
}

local.file_match "journal" {
  path_targets = [{
    __path__ = "/var/log/fakejournal/*.log",
    job      = "journald",
    host     = "node-a",
    unit     = "fake-unit.service",
    nodename = "node-a",
    level    = "info",
  }]
}

loki.source.file "journal" {
  targets    = local.file_match.journal.targets
  forward_to = [loki.write.sink.receiver, LEG_JOURNAL]
}
"""

LEGS = {
    "otel": ("otelcol.receiver.loki.nomad.receiver", "otelcol.receiver.loki.journal.receiver", r"""
otelcol.receiver.loki "nomad" {
  output {
    logs = [otelcol.exporter.otlphttp.nomad.input]
  }
}

otelcol.receiver.loki "journal" {
  output {
    logs = [otelcol.exporter.otlphttp.journal.input]
  }
}

otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = local.file.openobserve_token.content
}

otelcol.exporter.otlphttp "nomad" {
  client {
    endpoint = "http://spl-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
    headers  = { "stream-name" = "nomad" }
  }
}

otelcol.exporter.otlphttp "journal" {
  client {
    endpoint = "http://spl-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
    headers  = { "stream-name" = "journal" }
  }
}
"""),
    "lokiw": ("loki.write.o2_nomad.receiver", "loki.write.o2_journal.receiver", r"""
loki.write "o2_nomad" {
  endpoint {
    url     = "http://spl-o2:5080/api/default/loki/api/v1/push"
    headers = { "stream-name" = "nomad" }
    basic_auth {
      username = "alloy"
      password = local.file.openobserve_token.content
    }
  }
}

loki.write "o2_journal" {
  endpoint {
    url     = "http://spl-o2:5080/api/default/loki/api/v1/push"
    headers = { "stream-name" = "journal" }
    basic_auth {
      username = "alloy"
      password = local.file.openobserve_token.content
    }
  }
}
"""),
}

SINK = """
loki.source.api "in" {
  http {
    listen_address = "0.0.0.0"
    listen_port    = 3100
  }
  forward_to = [loki.echo.out.receiver]
}
loki.echo "out" { }
"""


def chk(name, cond, detail=""):
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:400]}", flush=True)
    return bool(cond)


def cleanup():
    sh("docker", "rm", "-f", *[f"spl-{v}" for v in VARIANTS], SINKN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


def put(container, path, text):
    p = os.path.join(WORK, "f")
    with open(p, "w") as f:
        f.write(text)
    sh("docker", "cp", p, f"{container}:{path}")


def start_alloy(name, cfg, token=None):
    sh("docker", "create", "--name", name, "--network", NET, "--network-alias", name, ALLOY,
       "run", "/etc/alloy/config.alloy", "--server.http.listen-addr=0.0.0.0:12345",
       "--storage.path=/tmp/alloy", "--stability.level=experimental")
    put(name, "/etc/alloy/config.alloy", cfg)
    if token is not None:
        d = tempfile.mkdtemp(dir=WORK)
        with open(os.path.join(d, "openobserve_token"), "w") as f:
            f.write(token)
        sh("docker", "cp", d, f"{name}:/secrets")
    sh("docker", "start", name)
    if token is not None:
        sh("docker", "exec", "-u", "0", name, "mkdir", "-p",
           f"/nomad/alloc/{ALLOC}/alloc/logs", "/var/log/fakejournal")


def set_token(name, token):
    sh("docker", "exec", "-u", "0", "-e", f"T={token}", name, "sh", "-c",
       'printf "%s" "$T" > /secrets/openobserve_token.new && mv /secrets/openobserve_token.new /secrets/openobserve_token')


def nomad_line(v, phase, i):
    return json.dumps({"level": "info", "msg": "invented web line, with spaces", "m": f"{TAG}-{v}-{phase}-n{i}"})


def journal_line(v, phase, i):
    return f"fake-unit[123]: invented journal line m={TAG}-{v}-{phase}-j{i} \"quoted\""


def append(name, nomad, journal):
    for path, lines in ((f"/nomad/alloc/{ALLOC}/alloc/logs/web.stdout.0", nomad),
                        ("/var/log/fakejournal/fake.log", journal)):
        if lines:
            sh("docker", "exec", "-u", "0", "-e", "L=" + "\n".join(lines), "-e", f"F={path}", name, "sh", "-c",
               'printf "%s\\n" "$L" >> "$F"')


def sink_count(marker):
    out = subprocess.run(["docker", "logs", SINKN], capture_output=True, text=True)
    return (out.stdout + out.stderr).count(marker)


def streams():
    s, b = call(BASE, "GET", "/api/default/streams?type=logs", ROOT)
    try:
        return [x["name"] for x in json.loads(b).get("list", [])]
    except Exception:
        return []


def hits(stream):
    now = int(time.time() * 1e6)
    body = {"query": {"sql": f'SELECT * FROM "{stream}"', "start_time": now - 3600 * 10**6,
                      "end_time": now + 60 * 10**6, "from": 0, "size": 5000}}
    s, b = call(BASE, "POST", "/api/default/_search?type=logs", ROOT, body)
    try:
        return json.loads(b).get("hits", [])
    except Exception:
        return []


def find(marker):
    """{stream: [records]} whose JSON contains marker, over every logs stream."""
    out = {}
    for st in streams():
        rs = [h for h in hits(st) if marker in json.dumps(h)]
        if rs:
            out[st] = rs
    return out


def wait_find(marker, want, secs=60):
    got = {}
    for _ in range(secs // 5):
        got = find(marker)
        if sum(len(v) for v in got.values()) >= want:
            break
        time.sleep(5)
    return got


def has_label(rec, key, val):
    return any(k.lower().endswith(key) and v == val for k, v in rec.items())


def body_intact(rec, line):
    return any(v == line for v in rec.values())


def logs_tail(name, keys, n=6):
    out = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
    lines = [l[:300] for l in (out.stdout + out.stderr).splitlines() if any(k in l for k in keys)]
    print(f"  {name} log lines matching {keys}: {len(lines)}", *lines[-n:], sep="\n    ", flush=True)


def deliver(v, token):
    """Phase ok: both sources, right stream, label columns, body intact."""
    name = f"spl-{v}"
    nl = [nomad_line(v, "ok", i) for i in range(3)]
    jl = [journal_line(v, "ok", i) for i in range(3)]
    append(name, nl, jl)
    got = wait_find(f"{TAG}-{v}-ok-", 6, 75)
    print(f"  {v}: found in streams", {k: len(r) for k, r in got.items()}, flush=True)
    for st, rs in got.items():
        print(f"  {v}: sample record in {st}:", json.dumps(rs[0])[:700], flush=True)
    n = [r for r in got.get("nomad", []) if f"{TAG}-{v}-ok-n" in json.dumps(r)]
    j = [r for r in got.get("journal", []) if f"{TAG}-{v}-ok-j" in json.dumps(r)]
    ok = all([
        chk(f"{v}: 3 nomad lines in stream nomad", len(n) == 3, len(n)),
        chk(f"{v}: 3 journal lines in stream journal", len(j) == 3, len(j)),
        chk(f"{v}: nomad columns host/task/alloc_id/stream", n and all(
            has_label(r, "host", "node-a") and has_label(r, "task", "web")
            and has_label(r, "alloc_id", ALLOC) and has_label(r, "stream", "stdout") for r in n),
            sorted(n[0].keys()) if n else "none"),
        chk(f"{v}: journal columns host/unit/nodename/level", j and all(
            has_label(r, "host", "node-a") and has_label(r, "unit", "fake-unit.service")
            and has_label(r, "nodename", "node-a") and has_label(r, "level", "info") for r in j),
            sorted(j[0].keys()) if j else "none"),
        chk(f"{v}: bodies intact", n and j and all(any(body_intact(r, l) for r in n) for l in nl)
            and all(any(body_intact(r, l) for r in j) for l in jl)),
    ])
    chk(f"{v}: sink leg got the 6 lines", sink_count(f"{TAG}-{v}-ok-") >= 6, sink_count(f"{TAG}-{v}-ok-"))
    logs_tail(SINKN, ["loki.echo", "level=error", "level=warn"], 4)
    logs_tail(name, ["loki.write", "level=error", "level=warn"], 4)
    return ok


def fanout_401(v, token):
    name = f"spl-{v}"
    set_token(name, "o2oi_" + "x" * 30)
    time.sleep(8)
    append(name, [nomad_line(v, "bad", i) for i in range(3)], [journal_line(v, "bad", i) for i in range(3)])
    time.sleep(20)
    sc = sink_count(f"{TAG}-{v}-bad-")
    o2 = sum(len(r) for r in find(f"{TAG}-{v}-bad-").values())
    logs_tail(name, ["401", "Unauthorized", "status code"])
    r = chk(f"{v}: wrong token -> sink still gets 6, OpenObserve 0", sc >= 6 and o2 == 0, f"sink={sc} o2={o2}")
    set_token(name, token)
    time.sleep(8)
    return r


def fanout_down():
    """Stop OpenObserve; append lines every 3 s for 60 s; sink must keep up."""
    sh("docker", "stop", O2N)
    res = {v: [] for v in VARIANTS}
    for i in range(20):
        for v in VARIANTS:
            append(f"spl-{v}", [nomad_line(v, "down", i)], [journal_line(v, "down", i)])
        time.sleep(3)
    time.sleep(10)
    for v in VARIANTS:
        sc = sink_count(f"{TAG}-{v}-down-")
        res[v] = chk(f"{v}: OpenObserve stopped 70 s -> sink got 40 of 40", sc >= 40, sc)
        logs_tail(f"spl-{v}", ["connection refused", "no such host", "error", "level=warn"], 4)
    sh("docker", "start", O2N)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    got = {v: wait_find(f"{TAG}-{v}-down-", 40, 120) for v in VARIANTS}
    for v in VARIANTS:
        print(f"  {v}: after restart OpenObserve holds", sum(len(r) for r in got[v].values()),
              "of 40 down-phase lines", flush=True)
    return res


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "O2_OPENFGA_ENABLED": "true", "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080"]
    for k, val in env.items():
        args += ["-e", f"{k}={val}"]
    sh(*args, O2_ENT)
    wait_http(f"{BASE}/healthz", "openobserve", O2N)
    time.sleep(5)
    s, b = call(BASE, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    chk("root mints ingestion token alloy", s == 200, s)
    s, b = call(BASE, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next((t["token"] for t in json.loads(b).get("data", []) if t.get("name") == "alloy"), "")
    if not chk("token is o2oi_", token.startswith("o2oi_"), token[:5]):
        sys.exit(1)

    start_alloy(SINKN, SINK)
    for v in VARIANTS:
        nomad_leg, journal_leg, legs = LEGS[v]
        cfg = COMMON.replace("LEG_NOMAD", nomad_leg).replace("LEG_JOURNAL", journal_leg) + legs
        start_alloy(f"spl-{v}", cfg, token)
    time.sleep(15)
    for v in VARIANTS:
        logs_tail(f"spl-{v}", ["level=error", "Error"], 5)

    for v in VARIANTS:
        print(f"== {v}: delivery", flush=True)
        summary[v] = {"deliver": deliver(v, token)}
    print("streams now:", streams(), flush=True)
    for v in VARIANTS:
        print(f"== {v}: 401 fan-out", flush=True)
        summary[v]["fanout_401"] = fanout_401(v, token)
    print("== stopped OpenObserve fan-out", flush=True)
    for v, r in fanout_down().items():
        summary[v]["fanout_down"] = r
    print("SUMMARY", json.dumps(summary), flush=True)
    for v in VARIANTS:
        print(f"---- {v} config ----")
        nomad_leg, journal_leg, legs = LEGS[v]
        print(legs)
    return 0 if any(s["deliver"] for s in summary.values()) else 1


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        cleanup()
    sys.exit(rc)
