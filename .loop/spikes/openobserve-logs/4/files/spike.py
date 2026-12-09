"""R3: does Alloy v1.19.2 accept max_age / tail_from_end, skip old lines on a
fresh start, and keep the first lines of files discovered after start?

Exit 0 iff (1) both attributes load, (2) old lines in a file present at start
are not sent, and (3) lines written to files created after start all arrive.
All data is invented. Writable paths are tmpfs.
"""

import subprocess
import sys
import time
import uuid

IMG = "grafana/alloy:v1.19.2"
NAME = f"spike-r3-{uuid.uuid4().hex[:6]}"
SYNC = "5s"

CFG = f"""
local.file_match "alloc" {{
  path_targets = [{{ __path__ = "/alloc/**/*.std*.*" }}]
  sync_period  = "{SYNC}"
}}

loki.source.file "alloc" {{
  targets       = local.file_match.alloc.targets
  tail_from_end = true
  forward_to    = [loki.echo.sink.receiver]
}}

loki.source.journal "node" {{
  max_age    = "1h"
  path       = "/jr"
  forward_to = [loki.echo.sink.receiver]
}}

loki.echo "sink" {{ }}
"""

BOGUS = CFG.replace('max_age    = "1h"', 'max_agee   = "1h"')

results = {}


def sh(*a, check=True, inp=None):
    r = subprocess.run(a, capture_output=True, text=True, input=inp)
    if check and r.returncode:
        print("CMD FAILED", a, r.stdout, r.stderr)
    return r


def validate(cfg):
    return sh("docker", "run", "--rm", "-i", "--entrypoint", "sh", IMG, "-c",
              "cat > /tmp/c.alloy && /bin/alloy validate /tmp/c.alloy",
              inp=cfg, check=False)


def ex(cmd):
    return sh("docker", "exec", NAME, "sh", "-c", cmd)


def write_lines(path, prefix, n):
    lines = "\\n".join(f"{prefix}-{i}" for i in range(1, n + 1))
    ex(f"mkdir -p $(dirname {path}) && printf '{lines}\\n' >> {path}")


def logs():
    r = sh("docker", "logs", NAME, check=False)
    return r.stdout + r.stderr


def check(name, ok, detail=""):
    results[name] = ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}", flush=True)


def main():
    v = validate(CFG)
    print("validate good:", v.returncode, v.stdout.strip(), v.stderr.strip()[-400:])
    b = validate(BOGUS)
    print("validate bogus:", b.returncode, b.stderr.strip()[-400:])
    check("(1) max_age and tail_from_end accepted; bogus attr rejected",
          v.returncode == 0 and b.returncode != 0)

    sh("docker", "run", "-d", "--name", NAME,
       "--tmpfs", "/tmp/alloy", "--tmpfs", "/alloc", "--tmpfs", "/jr",
       "--entrypoint", "sh", IMG, "-c", "sleep 3600")
    try:
        # file present before Alloy starts, with old lines (re-registration case)
        write_lines("/alloc/a1/alloc/logs/web.stdout.0", "OLD", 5)
        sh("docker", "exec", "-i", NAME, "sh", "-c", "cat > /tmp/c.alloy", inp=CFG)
        ex("ls /alloc/a1/alloc/logs; wc -c /tmp/c.alloy")
        sh("docker", "exec", "-d", NAME, "sh", "-c",
           "/bin/alloy run /tmp/c.alloy --storage.path=/tmp/alloy "
           "--server.http.listen-addr=127.0.0.1:12345 > /proc/1/fd/1 2>&1")
        time.sleep(4)
        write_lines("/alloc/a1/alloc/logs/web.stdout.0", "APPEND", 5)

        # new allocation dir + file written right away, before next sync
        time.sleep(1)
        write_lines("/alloc/a2/alloc/logs/api.stdout.0", "NEWALLOC", 5)
        # Nomad-style rotation: a new index file appears with lines already in it
        write_lines("/alloc/a1/alloc/logs/web.stdout.1", "ROTNEW", 5)
        # rename-style rotation: .0 moved away, a fresh .0 written
        ex("mv /alloc/a1/alloc/logs/web.stdout.0 /alloc/a1/alloc/logs/web.stdout.old")
        write_lines("/alloc/a1/alloc/logs/web.stdout.0", "ROTRENAME", 5)
        time.sleep(15)
        # lines written after discovery, for comparison
        write_lines("/alloc/a2/alloc/logs/api.stdout.0", "LATER", 5)
        time.sleep(6)

        lg = logs()
        def c(p):
            return sum(1 for i in range(1, 6) if f"{p}-{i}" in lg)
        counts = {p: c(p) for p in ["OLD", "APPEND", "NEWALLOC", "ROTNEW", "ROTRENAME", "LATER"]}
        print("counts of 5:", counts)
        print("--- alloy log lines (tail/journal related) ---")
        for line in lg.splitlines():
            if any(k in line for k in ("tail", "journal", "error", "position", "level=warn")):
                print(line[:300])
        print("--- positions ---")
        print(ex("find /tmp/alloy -name 'positions*' -exec cat {} \\;").stdout)

        check("(2) old lines in a file present at start not sent", counts["OLD"] == 0, counts["OLD"])
        check("sanity: lines appended after start arrive", counts["APPEND"] == 5, counts["APPEND"])
        check("sanity: lines written after discovery arrive", counts["LATER"] == 5, counts["LATER"])
        check("(3a) new alloc file: first lines kept", counts["NEWALLOC"] == 5, counts["NEWALLOC"])
        check("(3b) new index file (.stdout.1): first lines kept", counts["ROTNEW"] == 5, counts["ROTNEW"])
        check("(3c) renamed-away .0 then fresh .0: first lines kept", counts["ROTRENAME"] == 5, counts["ROTRENAME"])
    finally:
        sh("docker", "rm", "-f", NAME, check=False)

    need = ["(1) max_age and tail_from_end accepted; bogus attr rejected",
            "(2) old lines in a file present at start not sent",
            "sanity: lines appended after start arrive",
            "(3a) new alloc file: first lines kept",
            "(3b) new index file (.stdout.1): first lines kept",
            "(3c) renamed-away .0 then fresh .0: first lines kept"]
    sys.exit(0 if all(results.get(k) for k in need) else 1)


if __name__ == "__main__":
    main()
