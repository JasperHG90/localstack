"""Does Alloy v1.19.2 discovery.file, reading the file the poller writes, feed
loki.enrich so a matched alloc's lines carry nomad_job on the Loki and OTLP
legs, unmatched lines pass without it, and a rewritten file (tmp then rename)
is picked up? Docker stands in for the node; two invented allocs, M (in the
file from the start) and U (added later by a rename).

Exit 0 only if every check holds; 1 if one fails; 2 if setup broke.
"""

import importlib.util
import json
import re
import subprocess
import sys
import time

POLLER = "/tmp/claude-1000/s/982613833943/scratchpad/live/nomad_alloc_targets.py"
IMAGE = "grafana/alloy:v1.19.2"
BOX = "busybox:1.36"
C = "nlj-r10-alloy"
VOLS = ["nlj-r10-data", "nlj-r10-logs", "nlj-r10-cfg", "nlj-r10-alloc"]
M = "11111111-aaaa-4bbb-8ccc-000000000001"
U = "22222222-aaaa-4bbb-8ccc-000000000002"
MPATH = f"/nomad/alloc/{M}/alloc/logs/web.stdout.0"
UPATH = f"/nomad/alloc/{U}/alloc/logs/web.stdout.0"

CONFIG = r"""
local.file_match "nomad_alloc" {
  path_targets = [{
    __path__ = "/nomad/alloc/*/alloc/logs/*.std*.[0-9]*",
    job      = "nomad",
    host     = "node-x",
  }]
  sync_period = "1s"
}
discovery.relabel "nomad_alloc" {
  targets = local.file_match.nomad_alloc.targets
  rule {
    source_labels = ["__path__"]
    regex         = "/nomad/alloc/([^/]+)/alloc/logs/[^.]+\\.std(?:out|err)\\.[0-9]+"
    target_label  = "alloc_id"
    replacement   = "$1"
  }
}
loki.source.file "nomad_alloc" {
  targets    = discovery.relabel.nomad_alloc.output
  forward_to = [loki.enrich.nomad_job.receiver]
}
discovery.file "nomad_allocs" {
  files            = ["/alloc/nomad_allocs.json"]
  refresh_interval = "15s"
}
loki.enrich "nomad_job" {
  targets            = discovery.file.nomad_allocs.targets
  target_match_label = "alloc_id"
  labels_to_copy     = ["nomad_job"]
  forward_to         = [loki.echo.out.receiver, otelcol.receiver.loki.nomad.receiver]
}
loki.echo "out" {}
otelcol.receiver.loki "nomad" {
  output { logs = [otelcol.exporter.debug.out.input] }
}
otelcol.exporter.debug "out" {
  verbosity = "detailed"
}
"""


def poller():
    spec = importlib.util.spec_from_file_location("poller", POLLER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sh(*args, stdin=None, check=True):
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       stdin=None if stdin is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr, sep="\n")
        raise SystemExit(2)
    return r


def box(script, stdin=None):
    return sh("docker", "run", "--rm", "-i", "-v", "nlj-r10-logs:/nomad/alloc",
              "-v", "nlj-r10-cfg:/cfg", "-v", "nlj-r10-alloc:/alloc",
              BOX, "sh", "-c", script, stdin=stdin).stdout


def write_targets(allocs):
    """The poller's own targets() output, written tmp-then-rename like write()."""
    data = json.dumps(poller().targets(allocs))
    box("cat > /alloc/nomad_allocs.json.tmp && mv /alloc/nomad_allocs.json.tmp /alloc/nomad_allocs.json",
        stdin=data)


def append(path, tags):
    box(f"mkdir -p $(dirname {path}); " + "".join(f'echo "invented line {t}" >> {path}; ' for t in tags))


def logs():
    r = sh("docker", "logs", C)
    return r.stdout + r.stderr


def labels_of(out, tag):
    for ln in out.splitlines():
        if "component_id=loki.echo.out" in ln and f'entry="invented line {tag}"' in ln:
            lab = re.search(r'labels="((?:[^"\\]|\\.)*)"', ln)
            return lab.group(1) if lab else ""
    return None


def cleanup():
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    for v in VOLS:
        subprocess.run(["docker", "volume", "rm", "-f", v], capture_output=True)


def wait_for(tag, timeout=30):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        lab = labels_of(logs(), tag)
        if lab is not None:
            return lab, round(time.monotonic() - t0, 1)
        time.sleep(0.5)
    return None, None


def main():
    cleanup()
    for v in VOLS:
        sh("docker", "volume", "create", v)
    box("cat > /cfg/config.alloy", stdin=CONFIG)
    write_targets([{"ID": M, "JobID": "invented-job"}])
    append(MPATH, ["M1"])
    append(UPATH, ["U1"])
    sh("docker", "run", "-d", "--name", C, "-v", "nlj-r10-data:/var/lib/alloy",
       "-v", "nlj-r10-logs:/nomad/alloc", "-v", "nlj-r10-cfg:/cfg", "-v", "nlj-r10-alloc:/alloc",
       IMAGE, "run", "/cfg/config.alloy", "--storage.path=/var/lib/alloy",
       "--stability.level=experimental")
    m1, _ = wait_for("M1")
    u1, _ = wait_for("U1")
    print(f"M1 (in the file before Alloy started) labels: {m1}")
    print(f"U1 labels: {u1}")
    time.sleep(10)
    append(MPATH, ["M2"])
    m2, _ = wait_for("M2")
    print(f"M2 (appended 10 s after start) labels: {m2}")

    # U's alloc appears in the file by a rename, as the poller writes it.
    write_targets([{"ID": M, "JobID": "invented-job"}, {"ID": U, "JobID": "other-job"}])
    t0 = time.monotonic()
    picked = None
    n = 0
    while time.monotonic() - t0 < 25:
        n += 1
        append(UPATH, [f"U2-{n}"])
        lab, _ = wait_for(f"U2-{n}", timeout=5)
        if lab and "other-job" in lab:
            picked = round(time.monotonic() - t0, 1)
            break
    print(f"U labelled after the rename within: {picked}s")
    time.sleep(6)
    out = logs()
    otlp_m = re.search(r"Body: Str\(invented line M2\)(?:(?!LogRecord #).)*?-> nomad_job: Str\(invented-job\)", out, re.S)
    sh("docker", "stop", C)
    print(f"startup race: line read before the first discovery.file load labelled: {bool(m1) and 'invented-job' in m1}")
    checks = {
        "matched line carries nomad_job (loki leg)": bool(m2) and "invented-job" in m2,
        "unmatched line passes without nomad_job": u1 is not None and "nomad_job" not in u1,
        "matched line carries nomad_job (OTLP attribute)": bool(otlp_m),
        "rewritten file picked up within 20 s": picked is not None and picked <= 20,
    }
    for k, v in checks.items():
        print(f"{'PASS' if v else 'FAIL'}: {k}")
    cleanup()
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
