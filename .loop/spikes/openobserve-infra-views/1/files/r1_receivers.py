"""R1: does Alloy v1.19.2 ship otelcol.receiver.hostmetrics and otelcol.receiver.postgresql,
and at which stability level? Local docker, invented data only.

Exit 0 only when both components load at generally-available or public-preview.
Also records the fallbacks: the OTel engine (`alloy otel`) receiver list, and the
metric names prometheus.exporter.unix / prometheus.exporter.postgres emit against postgres:18.
"""

import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ALLOY = "grafana/alloy:v1.19.2"
PG = "postgres:18-alpine"
NET, PGN, AN, OTN = "spike-r1-net", "spike-r1-pg", "spike-r1-alloy", "spike-r1-otel"
LEVELS = ["generally-available", "public-preview", "experimental"]
work = Path(tempfile.mkdtemp(prefix="r1-"))
work.chmod(0o755)


def sh(*a, check=True, timeout=60):
    r = subprocess.run(a, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        sys.exit(f"failed: {a}\n{r.stdout}{r.stderr}")
    return r.stdout + r.stderr


def cleanup():
    sh("docker", "rm", "-f", PGN, AN, OTN, check=False)
    sh("docker", "network", "rm", NET, check=False)


RECEIVERS = {
    "otelcol.receiver.hostmetrics": """
otelcol.receiver.hostmetrics "default" {
  scrapers {
    cpu {}
    memory {}
    filesystem {}
    network {}
  }
  output { metrics = [otelcol.exporter.otlphttp.sink.input] }
}""",
    "otelcol.receiver.postgresql": f"""
otelcol.receiver.postgresql "default" {{
  endpoint = "{PGN}:5432"
  username = "monitor"
  password = "invented-pw"
  tls {{ insecure = true }}
  output {{ metrics = [otelcol.exporter.otlphttp.sink.input] }}
}}""",
}
SINK = 'otelcol.exporter.otlphttp "sink" { client { endpoint = "http://127.0.0.1:1" } }\n'


def load(name, body, level):
    f = work / f"{name}.alloy"
    f.write_text(body + "\n" + SINK)
    f.chmod(0o644)
    out = sh("docker", "run", "--rm", "--network", NET, "-v", f"{f}:/c.alloy:ro", "--entrypoint", "sh",
             ALLOY, "-c", f"timeout 8 /bin/alloy run --stability.level={level} /c.alloy; echo EXIT=$?",
             check=False, timeout=40)
    errs = [l for l in out.splitlines() if l.startswith("Error:")]
    return errs


cleanup()
sh("docker", "network", "create", NET)
sh("docker", "run", "-d", "--name", PGN, "--network", NET, "-e", "POSTGRES_PASSWORD=invented-root",
   PG)
for _ in range(60):
    if subprocess.run(["docker", "exec", PGN, "pg_isready", "-q", "-U", "postgres"]).returncode == 0:
        break
    time.sleep(1)
time.sleep(2)
sh("docker", "exec", PGN, "psql", "-U", "postgres", "-c",
   "create role monitor login password 'invented-pw' in role pg_monitor")
print("postgres:", sh("docker", "exec", PGN, "postgres", "--version").strip())
print("alloy:", sh("docker", "run", "--rm", ALLOY, "--version").splitlines()[0])

found = {}
for name, body in RECEIVERS.items():
    found[name] = None
    for level in LEVELS:
        errs = load(name.split(".")[-1], body, level)
        print(f"[{name} @ {level}] errors: {errs[:2] or 'none'}")
        if not errs:
            found[name] = level
            break

print("\n== OTel engine (alloy otel, marked [EXPERIMENTAL]) receivers ==")
comp = sh("docker", "run", "--rm", ALLOY, "otel", "components")
recv = comp.split("receivers:")[1].split("processors:")[0]
names = re.findall(r"- name: (\S+)", recv)
print("receivers:", ", ".join(names))
for want in ("host_metrics", "postgresql"):
    blk = re.search(rf"- name: {want}\n(.*?)(?=\n    - name:|\Z)", recv, re.S)
    print(f"  {want}: {'present ' + ' '.join(blk.group(1).split()[-2:]) if blk else 'ABSENT'}")

print("\n== fallback: prometheus.exporter.unix + prometheus.exporter.postgres at default level ==")
fb = work / "fallback.alloy"
fb.write_text(f"""
prometheus.exporter.unix "default" {{ }}
prometheus.exporter.postgres "default" {{
  data_source_names = ["postgresql://monitor:invented-pw@{PGN}:5432/postgres?sslmode=disable"]
}}
""")
fb.chmod(0o644)
sh("docker", "run", "-d", "--name", AN, "--network", NET, "-p", "12399:12345", "-v", f"{fb}:/c.alloy:ro",
   ALLOY, "run", "--server.http.listen-addr=0.0.0.0:12345", "/c.alloy")
time.sleep(8)
for comp_id, prefix in (("prometheus.exporter.unix.default", "node_"),
                        ("prometheus.exporter.postgres.default", "pg_")):
    try:
        body = urllib.request.urlopen(f"http://127.0.0.1:12399/api/v0/component/{comp_id}/metrics",
                                      timeout=15).read().decode()
        ms = sorted({l.split("{")[0].split(" ")[0] for l in body.splitlines()
                     if l.startswith(prefix)})
        print(f"{comp_id}: {len(ms)} {prefix}* metric names, e.g. {ms[:12]}")
        if prefix == "pg_":
            print("  pg_up:", [l for l in body.splitlines() if l.startswith("pg_up")])
    except Exception as e:
        print(f"{comp_id}: fetch failed {e}")
        print(sh("docker", "logs", AN, check=False)[-1500:])
cleanup()

print("\nresult:", found)
usable = {"generally-available", "public-preview"}
ok = all(v in usable for v in found.values())
print("both receivers usable at GA/public-preview:", ok)
sys.exit(0 if ok else 1)
