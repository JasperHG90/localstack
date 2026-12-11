"""R4 (nomad-log-job-label): does loki.enrich in Alloy v1.19.2
(--stability.level=experimental) behave as the plan reads?

1. Unmatched lines pass through loki.enrich, without delay versus matched lines.
2. nomad_job reaches the OTLP log attributes via otelcol.receiver.loki.
3. Inserting loki.enrich after loki.source.file and restarting keeps the
   positions.yml key and offset, so no line is re-sent (also R2's claim that
   the file targets and positions do not change).

Docker stands in for the node. Two invented allocs: M (in the fake discovery
target list, gets nomad_job) and U (absent, should pass unlabelled). The file
targets use the same glob and relabel rules as alloy.hcl. loki.echo stands in
for loki.write; otelcol.exporter.debug stands in for the OTLP exporter.

Exit 0 only if all three hold; 1 if any fails; 2 if setup broke.
"""

import re
import subprocess
import sys
import time

IMAGE = "grafana/alloy:v1.19.2"
BOX = "busybox:1.36"
C = "nlj-r4-alloy"
VOLS = ["nlj-r4-data", "nlj-r4-logs", "nlj-r4-cfg"]
M = "11111111-aaaa-4bbb-8ccc-000000000001"
U = "22222222-aaaa-4bbb-8ccc-000000000002"
MPATH = f"/nomad/alloc/{M}/alloc/logs/web.stdout.0"
UPATH = f"/nomad/alloc/{U}/alloc/logs/web.stdout.0"

BASE = r"""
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
  rule {
    source_labels = ["__path__"]
    regex         = "/nomad/alloc/[^/]+/alloc/logs/([^.]+)\\.std(?:out|err)\\.[0-9]+"
    target_label  = "task"
    replacement   = "$1"
  }
}
loki.source.file "nomad_alloc" {
  targets    = discovery.relabel.nomad_alloc.output
  forward_to = %FORWARD%
}
loki.echo "out" {}
otelcol.receiver.loki "nomad" {
  output { logs = [otelcol.exporter.debug.out.input] }
}
otelcol.exporter.debug "out" {
  verbosity = "detailed"
}
"""

ENRICH = """
discovery.relabel "containers" {
  targets = [
    {"__meta_docker_container_label_alloc_id" = "%M%", "__meta_docker_container_label_job_name" = "invented-job"},
  ]
  rule {
    source_labels = ["__meta_docker_container_label_alloc_id"]
    target_label  = "alloc_id"
  }
  rule {
    source_labels = ["__meta_docker_container_label_job_name"]
    target_label  = "nomad_job"
  }
  rule {
    regex  = "__meta_.*"
    action = "labeldrop"
  }
}
loki.enrich "nomad_job" {
  targets            = discovery.relabel.containers.output
  target_match_label = "alloc_id"
  labels_to_copy     = ["nomad_job"]
  forward_to         = [loki.echo.out.receiver, otelcol.receiver.loki.nomad.receiver]
}
""".replace("%M%", M)

CFG_A = BASE.replace("%FORWARD%", "[loki.echo.out.receiver, otelcol.receiver.loki.nomad.receiver]")
CFG_B = BASE.replace("%FORWARD%", "[loki.enrich.nomad_job.receiver]") + ENRICH


def sh(*args, stdin=None, check=True):
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       stdin=None if stdin is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr, sep="\n")
        raise SystemExit(2)
    return r


def box(script, stdin=None):
    return sh("docker", "run", "--rm", "-i",
              "-v", "nlj-r4-data:/data", "-v", "nlj-r4-logs:/nomad/alloc", "-v", "nlj-r4-cfg:/cfg",
              BOX, "sh", "-c", script, stdin=stdin).stdout


def positions():
    return box("cat /data/loki.source.file.nomad_alloc/positions.yml 2>&1").strip()


def parse_positions(text):
    out = {}
    for m in re.finditer(r"path: (\S+)\n\s+labels: '([^']*)'\n\s+: \"(\d+)\"", text):
        out[(m.group(1), m.group(2))] = int(m.group(3))
    return out


def logs():
    r = sh("docker", "logs", C)
    return r.stdout + r.stderr


def echo_entries(out):
    """(line text, labels string) for each loki.echo line."""
    res = []
    for ln in out.splitlines():
        if "component_id=loki.echo.out" not in ln:
            continue
        e = re.search(r'entry="(invented line [^"]+)"', ln)
        lab = re.search(r'labels="((?:[^"\\]|\\.)*)"', ln)
        if e:
            res.append((e.group(1), lab.group(1) if lab else ""))
    return res


def count(out, tag):
    return sum(1 for e, _ in echo_entries(out) if e == f"invented line {tag}")


def append(path, tags):
    box("".join(f'echo "invented line {t}" >> {path}; ' for t in tags))


def file_size(path):
    return int(box(f"wc -c < {path}").strip())


def cleanup():
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    for v in VOLS:
        subprocess.run(["docker", "volume", "rm", "-f", v], capture_output=True)


def start_new():
    sh("docker", "run", "-d", "--name", C,
       "-v", "nlj-r4-data:/var/lib/alloy", "-v", "nlj-r4-logs:/nomad/alloc", "-v", "nlj-r4-cfg:/cfg",
       IMAGE, "run", "/cfg/config.alloy", "--storage.path=/var/lib/alloy",
       "--stability.level=experimental")


def main():
    cleanup()
    for v in VOLS:
        sh("docker", "volume", "create", v)
    box(f"mkdir -p $(dirname {MPATH}) $(dirname {UPATH})")
    append(MPATH, ["Ma1", "Ma2", "Ma3"])
    append(UPATH, ["Ua1", "Ua2", "Ua3"])

    # Phase A: today's pipeline, no loki.enrich.
    box("cat > /cfg/config.alloy", stdin=CFG_A)
    start_new()
    time.sleep(10)
    sh("docker", "stop", C)
    out_a = logs()
    sent_a = sum(count(out_a, t) for t in ("Ma1", "Ma2", "Ma3", "Ua1", "Ua2", "Ua3"))
    pos_a_text = positions()
    pos_a = parse_positions(pos_a_text)
    print(f"--- A (no enrich): a-lines echoed {sent_a} (want 6)")
    print(pos_a_text)
    if sent_a != 6 or len(pos_a) != 2:
        print("setup did not work")
        print(out_a[-4000:])
        return 2

    # Phase B: insert loki.enrich, restart, with 2 lines appended while down.
    append(MPATH, ["Mb1", "Mb2"])
    append(UPATH, ["Ub1", "Ub2"])
    box("cat > /cfg/config.alloy", stdin=CFG_B)
    sh("docker", "start", C)
    time.sleep(10)
    out_b = logs()
    if "Error:" in out_b and "loki.enrich" in out_b:
        print(out_b[-3000:])
        return 2
    replayed = sum(count(out_b, t) for t in ("Ma1", "Ma2", "Ma3", "Ua1", "Ua2", "Ua3")) - sent_a
    b_ok = all(count(out_b, t) == 1 for t in ("Mb1", "Mb2", "Ub1", "Ub2"))
    print(f"--- B (enrich added, restart): a-lines re-sent {replayed} (want 0); "
          f"b-lines each once: {b_ok}")

    # Live latency, matched vs unmatched, appended at the same moment.
    t0 = time.monotonic()
    append(MPATH, ["Mc1"])
    append(UPATH, ["Uc1"])
    seen = {}
    while time.monotonic() - t0 < 20 and len(seen) < 2:
        out = logs()
        for t in ("Mc1", "Uc1"):
            if t not in seen and count(out, t):
                seen[t] = round(time.monotonic() - t0, 2)
        time.sleep(0.2)
    print(f"--- latency after append (s, incl. docker logs polling): {seen}")

    time.sleep(6)  # let the batch-free debug exporter flush
    sh("docker", "stop", C)
    out_final = logs()
    pos_b_text = positions()
    pos_b = parse_positions(pos_b_text)
    print("--- positions after B:")
    print(pos_b_text)

    labels = {e.removeprefix("invented line "): l for e, l in echo_entries(out_final)}
    print("--- loki.echo labels:")
    for t in ("Mb1", "Ub1", "Mc1", "Uc1"):
        print(f"  {t}: {labels.get(t)}")
    m_lab = all('nomad_job=\\"invented-job\\"' in labels.get(t, "") or 'nomad_job="invented-job"' in labels.get(t, "")
                for t in ("Mb1", "Mc1"))
    u_lab = all(t in labels and "nomad_job" not in labels[t] for t in ("Ub1", "Uc1"))

    # OTLP: debug exporter prints each LogRecord with Body and Attributes.
    recs = re.split(r"LogRecord #\d+", out_final)
    otlp = {}
    for r in recs:
        b = re.search(r"Body: Str\(invented line (\w+)\)", r)
        if b:
            otlp[b.group(1)] = re.findall(r"-> (\S+): Str\(([^)]*)\)", r)
    print("--- OTLP attributes:")
    for t in ("Mb1", "Ub1", "Mc1", "Uc1"):
        print(f"  {t}: {otlp.get(t)}")
    otlp_m = all(("nomad_job", "invented-job") in otlp.get(t, []) for t in ("Mb1", "Mc1"))
    otlp_u = all(t in otlp and not any(k == "nomad_job" for k, _ in otlp[t]) for t in ("Ub1", "Uc1"))

    same_keys = set(pos_a) == set(pos_b)
    msize, usize = file_size(MPATH), file_size(UPATH)
    offsets_ok = all(pos_b.get(k) == (msize if k[0] == MPATH else usize) for k in pos_a)
    no_delay = len(seen) == 2 and seen["Uc1"] <= seen["Mc1"] + 1.0

    checks = {
        "no replay after adding enrich": replayed == 0 and b_ok,
        "positions keys unchanged": same_keys,
        "positions offsets at end of file": offsets_ok,
        "unmatched lines pass, no nomad_job": u_lab,
        "unmatched not delayed vs matched": no_delay,
        "matched lines get nomad_job (loki leg)": m_lab,
        "nomad_job in OTLP attributes (matched)": otlp_m,
        "no nomad_job in OTLP attributes (unmatched)": otlp_u,
    }
    for k, v in checks.items():
        print(f"{'PASS' if v else 'FAIL'}: {k}")
    if not all(checks.values()):
        print("--- tail of alloy log")
        print(out_final[-3000:])
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    rc = 2
    try:
        rc = main()
    finally:
        cleanup()
    sys.exit(rc)
