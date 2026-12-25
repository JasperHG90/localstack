"""R2: can Alloy v1.19.2 write its storage path on a root:root 0700 directory,
and do loki.source.file positions survive a stop and start?

Docker stands in for podman (not installed). A named volume chmod'ed 0700
root:root plays the mkdir plugin's directory. Exit 0 iff Alloy runs as its
image default user, writes positions there, and after a restart resumes from
the saved offset (sends only the lines appended while it was down).
"""

import re
import subprocess
import sys
import time

IMAGE = "grafana/alloy:v1.19.2"
BOX = "busybox:1.36"
C = "adp-r2-alloy"
VOLS = ["adp-r2-data", "adp-r2-logs", "adp-r2-cfg"]

CONFIG = """
local.file_match "app" {
  path_targets = [{"__path__" = "/logs/app.log", "job" = "invented"}]
}
loki.source.file "app" {
  targets    = local.file_match.app.targets
  forward_to = [loki.echo.out.receiver]
}
loki.echo "out" {}
"""


def sh(*args, stdin=None, check=True):
    r = subprocess.run(args, input=stdin, capture_output=True, text=True,
                       stdin=None if stdin is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(args), r.stdout, r.stderr, sep="\n")
        raise SystemExit(2)
    return r


def box(script, stdin=None):
    return sh("docker", "run", "--rm", "-i",
              "-v", "adp-r2-data:/data", "-v", "adp-r2-logs:/logs", "-v", "adp-r2-cfg:/cfg",
              BOX, "sh", "-c", script, stdin=stdin).stdout


def positions():
    return box("cat /data/loki.source.file.app/positions.yml 2>&1; echo; ls -la /data /data/loki.source.file.app 2>&1")


def offset(text):
    m = re.search(r"/logs/app\.log.*?: \"(\d+)\"", text, re.S)
    return int(m.group(1)) if m else None


def log_size():
    return int(box("wc -c < /logs/app.log").strip())


def cleanup():
    subprocess.run(["docker", "rm", "-f", C], capture_output=True)
    for v in VOLS:
        subprocess.run(["docker", "volume", "rm", "-f", v], capture_output=True)


def main():
    cleanup()
    user = sh("docker", "image", "inspect", IMAGE, "--format", "{{.Config.User}}").stdout.strip()
    ident = sh("docker", "run", "--rm", "--entrypoint", "id", IMAGE).stdout.strip()
    print(f"image Config.User={user!r}; id in container: {ident}")

    for v in VOLS:
        sh("docker", "volume", "create", v)
    box("chown 0:0 /data && chmod 0700 /data && cat > /cfg/config.alloy", stdin=CONFIG)
    box("for i in 1 2 3 4 5; do echo \"invented line $i before restart\"; done > /logs/app.log")
    print("storage dir before Alloy:", box("ls -ld /data").strip())

    sh("docker", "run", "-d", "--name", C,
       # volume-nocopy: without it docker copies the image's /var/lib/alloy
       # (owned by uid 473) into the empty volume, which a podman bind mount
       # of the mkdir plugin's directory would not do.
       "--mount", "type=volume,src=adp-r2-data,dst=/var/lib/alloy,volume-nocopy",
       "-v", "adp-r2-logs:/logs", "-v", "adp-r2-cfg:/cfg",
       IMAGE, "run", "/cfg/config.alloy", "--storage.path=/var/lib/alloy")
    size1 = log_size()
    time.sleep(15)
    print(f"--- first run, while running (periodic save): offset {offset(positions())}, file size {size1}")
    sh("docker", "stop", C)
    p1 = positions()
    print(f"--- first run, after stop:\n{p1}")
    run1 = sh("docker", "logs", C).stderr + sh("docker", "logs", C).stdout
    sent1 = run1.count("before restart")
    print("permission errors in run 1:", len(re.findall(r"permission denied", run1, re.I)))

    box("for i in 6 7 8; do echo \"invented line $i while stopped\"; done >> /logs/app.log")
    size2 = log_size()
    sh("docker", "start", C)
    time.sleep(15)
    print(f"--- second run, while running: offset {offset(positions())}, file size {size2}")
    sh("docker", "stop", C)
    p2 = positions()
    print(f"--- second run, after stop:\n{p2}")
    allout = sh("docker", "logs", C).stderr + sh("docker", "logs", C).stdout
    sent_before_total = allout.count("before restart")
    sent_while = allout.count("while stopped")
    print(f"echoed: 'before restart' first run={sent1}, total={sent_before_total}; 'while stopped' total={sent_while}")
    print("permission errors overall:", len(re.findall(r"permission denied", allout, re.I)))

    ok = (offset(p1) == size1 and offset(p2) == size2
          and sent1 == 5 and sent_before_total == 5 and sent_while == 3)
    print("RESULT:", "PASS" if ok else "FAIL")
    if not ok:
        print(allout[-3000:])
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        cleanup()
    sys.exit(rc)
