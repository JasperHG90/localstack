"""R2 spike: can Loki's own static key list, size, and delete in the `loki` bucket?

Exits 0 only when the key authenticates, lists the bucket recursively, and
can put, remove and confirm removal of one probe object. Never prints the key
or any object name other than the probe.
"""

import json
import os
import subprocess
import sys
from urllib.parse import quote

SCRATCH = "/tmp/claude-1000/s/982613833943/scratchpad/spike-r2"
CONFIG = f"{SCRATCH}/mc"
HOST = "192.168.2.29:8333"
ALIAS = "lokikey"
PROBE = "loki-removal-spike-probe"


def human(n: int) -> str:
    size = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{n} B"


def mc(env, *args, stdin=None):
    return subprocess.run(
        ["/usr/local/bin/mc", "--config-dir", CONFIG, *args],
        env=env, input=stdin, capture_output=True, text=True,
    )


def main() -> int:
    raw = subprocess.run(
        ["vault", "kv", "get", "-mount=secret", "-format=json", "default/loki/seaweedfs"],
        capture_output=True, text=True, check=True,
    ).stdout
    data = json.loads(raw)["data"]["data"]
    ak, sk = data["access_key"], data["secret_key"]
    env = dict(os.environ)
    env[f"MC_HOST_{ALIAS}"] = f"http://{quote(ak, safe='')}:{quote(sk, safe='')}@{HOST}"
    env["MC_REGION"] = "us-east-1"
    ok = True

    # 1. auth + 2. recursive list of the loki bucket
    objects = total = 0
    p = subprocess.Popen(
        ["/usr/local/bin/mc", "--config-dir", CONFIG, "ls", "--recursive", "--json", f"{ALIAS}/loki"],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    errors = 0
    for line in p.stdout:
        rec = json.loads(line)
        if rec.get("status") == "error":
            errors += 1
            print("list error:", rec.get("error", {}).get("message"))
            continue
        if rec.get("type") == "file":
            objects += 1
            total += int(rec.get("size", 0))
    p.wait()
    print(f"list loki recursive: exit={p.returncode} errors={errors}")
    print(f"loki bucket: {objects} objects, {total} bytes ({human(total)})")
    if p.returncode != 0 or errors:
        print("stderr:", p.stderr.read().strip()[:500])
        ok = False

    du = mc(env, "du", "--json", f"{ALIAS}/loki")
    if du.returncode == 0:
        for line in du.stdout.splitlines():
            rec = json.loads(line)
            if "size" in rec:
                print(f"mc du: size={rec['size']} bytes ({human(int(rec['size']))}) objects={rec.get('objects')}")
    else:
        print("mc du failed:", du.stdout.strip()[:300], du.stderr.strip()[:300])

    # other buckets: expect refusal or only loki
    lsb = mc(env, "ls", "--json", f"{ALIAS}")
    names = []
    for line in lsb.stdout.splitlines():
        rec = json.loads(line)
        if rec.get("status") == "error":
            print("bucket list error:", rec.get("error", {}).get("message"))
        elif rec.get("key"):
            names.append(rec["key"].rstrip("/"))
    print(f"list buckets: exit={lsb.returncode} visible={len(names)} loki_visible={'loki' in names} others={len([n for n in names if n != 'loki'])}")

    # 3. put probe, remove, confirm gone
    probe_file = f"{SCRATCH}/{PROBE}"
    with open(probe_file, "w") as f:
        f.write("probe\n")
    put = mc(env, "cp", probe_file, f"{ALIAS}/loki/{PROBE}")
    print(f"put probe: exit={put.returncode}", put.stderr.strip()[:300])
    st = mc(env, "stat", f"{ALIAS}/loki/{PROBE}")
    print(f"stat probe after put: exit={st.returncode}")
    rm = mc(env, "rm", f"{ALIAS}/loki/{PROBE}")
    print(f"rm probe: exit={rm.returncode}", rm.stderr.strip()[:300])
    gone = mc(env, "stat", f"{ALIAS}/loki/{PROBE}")
    print(f"stat probe after rm: exit={gone.returncode} (non-zero means gone)")
    if put.returncode or st.returncode or rm.returncode or gone.returncode == 0:
        ok = False

    print("RESULT:", "risk does not hold" if ok else "risk holds")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
