"""R2 (nomad-log-job-label): does Alloy v1.19.2 loki.source.file replay a file
from the top when (a) its target gains a label, or (b) its target drops out of
discovery and comes back with the same labels?

Docker stands in for podman. Phase A tails 5 lines with labels {job}. Phase B
restarts Alloy with a config that adds nomad_job, after 2 lines were appended.
Phase C, in the same run as B, removes the target from discovery (a gate file
feeds a keep rule), appends 1 line, then brings it back. Lines are invented.

Exit 0 only if neither B nor C re-sends an already-sent line (risk does not
hold); exit 1 if either replays.
"""

import subprocess
import sys
import time

IMAGE = "grafana/alloy:v1.19.2"
BOX = "busybox:1.36"
C = "nlj-r2-alloy"
VOLS = ["nlj-r2-data", "nlj-r2-logs", "nlj-r2-cfg"]

CONFIG = """
local.file "gate" {
  filename       = "/cfg/gate"
  detector       = "poll"
  poll_frequency = "1s"
}
local.file_match "app" {
  path_targets = [{"__path__" = "/logs/app.log", "job" = "nomad"%s}]
  sync_period  = "1s"
}
discovery.relabel "app" {
  targets = local.file_match.app.targets
  rule {
    source_labels = ["job"]
    regex         = local.file.gate.content
    action        = "keep"
  }
}
loki.source.file "app" {
  targets    = discovery.relabel.app.output
  forward_to = [loki.echo.out.receiver]
}
loki.echo "out" {}
"""
EXTRA = ', "nomad_job" = "invented-job"'


def sh(*args, stdin=None, check=True):
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       stdin=None if stdin is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr, sep="\n")
        raise SystemExit(2)
    return r


def box(script, stdin=None):
    return sh("docker", "run", "--rm", "-i",
              "-v", "nlj-r2-data:/data", "-v", "nlj-r2-logs:/logs", "-v", "nlj-r2-cfg:/cfg",
              BOX, "sh", "-c", script, stdin=stdin).stdout


def positions():
    return box("cat /data/loki.source.file.app/positions.yml 2>&1").strip()


def logs():
    r = sh("docker", "logs", C)
    return r.stdout + r.stderr


def counts():
    out = logs()
    return {k: out.count(f"invented line {k}") for k in ("a", "b", "c")}


def cleanup():
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    for v in VOLS:
        subprocess.run(["docker", "volume", "rm", "-f", v], capture_output=True)


def main():
    cleanup()
    for v in VOLS:
        sh("docker", "volume", "create", v)
    box("cat > /cfg/config.alloy", stdin=CONFIG % "")
    box("printf nomad > /cfg/gate")
    box("for i in 1 2 3 4 5; do echo \"invented line a$i\"; done > /logs/app.log")

    sh("docker", "run", "-d", "--name", C,
       "-v", "nlj-r2-data:/var/lib/alloy", "-v", "nlj-r2-logs:/logs", "-v", "nlj-r2-cfg:/cfg",
       IMAGE, "run", "/cfg/config.alloy", "--storage.path=/var/lib/alloy")
    time.sleep(12)
    sh("docker", "stop", C)
    ca = counts()
    print(f"--- A (labels job only), after graceful stop: echoed {ca}")
    print(positions())

    box("for i in 6 7; do echo \"invented line b$i\"; done >> /logs/app.log")
    box("cat > /cfg/config.alloy", stdin=CONFIG % EXTRA)
    sh("docker", "start", C)
    time.sleep(12)
    cb = counts()
    print(f"--- B (nomad_job added, restart): echoed so far {cb}")
    print(positions())

    box("printf off > /cfg/gate")
    time.sleep(8)
    stopped = logs().count("stopped tailing file")
    print(f"--- C1 gate off: 'stopped tailing file' log lines so far: {stopped}")
    print(positions() or "(positions file empty)")
    box("echo \"invented line c8\" >> /logs/app.log")
    box("printf nomad > /cfg/gate")
    time.sleep(10)
    cc = counts()
    print(f"--- C2 gate back on, same labels: echoed so far {cc}")
    print(positions())
    sh("docker", "stop", C)

    replay_b = cb["a"] - ca["a"]
    replay_c = (cc["a"] - cb["a"]) + (cc["b"] - cb["b"])
    print(f"A sent a-lines: {ca['a']} (want 5)")
    print(f"B re-sent a-lines after the label change: {replay_b} (0 = resume, 5 = replay)")
    print(f"C re-sent a+b lines after drop and return: {replay_c} (0 = resume, 7 = replay)")
    if ca["a"] != 5:
        print("setup did not work")
        print(logs()[-4000:])
        return 2
    risk = replay_b > 0 or replay_c > 0
    print("RESULT:", "REPLAY (risk holds)" if risk else "RESUME (risk does not hold)")
    return 1 if risk else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        cleanup()
    sys.exit(rc)
