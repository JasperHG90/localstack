"""Time each backup-alert SQL over 26 h in production OpenObserve and sample its
memory (anon from memory.stat, memory.current, oom_kill) on orangepi4a every
0.5 s. Narrowed queries first, one at a time. Gate: wait while anon > 1250 MiB;
stop everything once a sample passes 1380 MiB anon. Exit 0 only when every query
returned its expected forced-run row and no sample passed 1380 MiB.
Prints counts, timings and hit timestamps only, never log bodies."""

import datetime as dt
import json
import os
import shlex
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
INFRA = "/home/vscode/workspace/deployments/infrastructure"
SSH = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes",
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
       "-o", "LogLevel=ERROR", "orangepi@192.168.2.29"]
MIB = 1024 * 1024
GATE, STOP = 1250, 1380
MINUTES = 1560

S3 = "SELECT _timestamp, body FROM \"nomad\" WHERE body LIKE '%backup-s3: done, exit 0%'"
PG = "SELECT _timestamp, body FROM \"nomad\" WHERE body LIKE '%backup-postgres: done%'"
QUERIES = [
    ("Q1t", S3 + " AND task = 'sync'", "backup-s3: done, exit 0", (12, 42)),
    ("Q2t", PG + " AND task = 'upload'", "backup-postgres: done", (12, 49)),
    ("Q1", S3, "backup-s3: done, exit 0", (12, 42)),
    ("Q2", PG, "backup-postgres: done", (12, 49)),
]

SAMPLER = r"""
d=$(ls -d /sys/fs/cgroup/nomad.slice/libpod-*.scope | while read s; do
  [ -n "$(cat $s/cgroup.procs $s/container/cgroup.procs 2>/dev/null | head -1)" ] || continue
  cat /proc/$(cat $s/container/cgroup.procs 2>/dev/null | head -1)/cmdline 2>/dev/null | tr '\0' ' ' | grep -q openobserve && echo $s; done | head -1)
[ -n "$d" ] || { echo NOCGROUP; exit 1; }
while :; do
  a=$(awk '$1=="anon"{print $2}' $d/memory.stat)
  o=$(awk '$1=="oom_kill"{print $2}' $d/memory.events)
  echo "$(date +%s.%N) $a $(cat $d/memory.current) $o"
  sleep 0.5
done
"""


def load_env():
    out = subprocess.run(["uv", "run", "localstack", "env"], cwd=INFRA,
                         capture_output=True, text=True, check=True).stdout
    env = dict(os.environ)
    for line in out.splitlines():
        if line.startswith("export "):
            k, _, v = line[7:].partition("=")
            env[k] = shlex.split(v)[0] if v else ""
    return env


class Sampler:
    def __init__(self):
        self.samples = []
        self.p = subprocess.Popen(SSH + ["bash", "-s"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True)
        self.p.stdin.write(SAMPLER)
        self.p.stdin.close()
        self.t = threading.Thread(target=self._read, daemon=True)
        self.t.start()

    def _read(self):
        for line in self.p.stdout:
            parts = line.split()
            if parts and parts[0] == "NOCGROUP":
                print("sampler: openobserve cgroup not found")
                return
            if len(parts) == 4:
                ts, a, c, o = parts
                self.samples.append((float(ts), int(a) / MIB, int(c) / MIB, int(o)))

    def last(self):
        return self.samples[-1] if self.samples else None

    def close(self):
        self.p.kill()


def main():
    env = load_env()
    sm = Sampler()
    for _ in range(40):
        if sm.last():
            break
        time.sleep(0.25)
    if not sm.last():
        print("no memory samples; abort")
        return 2
    oom0 = sm.last()[3]
    print(f"idle: anon {sm.last()[1]:.0f} MiB, current {sm.last()[2]:.0f} MiB, oom_kill {oom0}")
    ok = True
    stopped = False
    for name, sql, marker, (hh, mm) in QUERIES:
        waited = 0
        while sm.last()[1] > GATE and waited < 300:
            time.sleep(5)
            waited += 5
        if sm.last()[1] > GATE:
            print(f"{name}: anon still {sm.last()[1]:.0f} MiB after 300 s; skip rest")
            ok = False
            break
        before = sm.last()[1]
        t0 = time.time()
        q = subprocess.Popen(["bash", os.path.join(HERE, "oo_query.sh"), "secret", sql, str(MINUTES)],
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        while q.poll() is None:
            time.sleep(0.1)
            if sm.last()[1] > STOP:
                q.kill()
                stopped = True
                break
        wall = time.time() - t0
        out, err = q.communicate()
        time.sleep(3)
        win = [s for s in sm.samples if t0 - 0.5 <= s[0]]
        peak_a = max(s[1] for s in win)
        peak_c = max(s[2] for s in win)
        if stopped:
            print(f"{name}: STOP, anon passed {STOP} MiB (peak {peak_a:.0f}); nothing further runs")
            ok = False
            break
        if q.returncode != 0:
            print(f"{name}: query failed rc={q.returncode}: {err.strip()[:200]}")
            ok = False
            continue
        r = json.loads(out)
        hits = r.get("hits", [])
        want_lo = dt.datetime(2026, 12, 14, hh, mm - 8, tzinfo=dt.timezone.utc)
        want_hi = dt.datetime(2026, 12, 14, hh, mm + 8, tzinfo=dt.timezone.utc)
        stamps = []
        found = False
        for h in hits:
            t = dt.datetime.fromtimestamp(h["_timestamp"] / 1e6, dt.timezone.utc)
            stamps.append(t.strftime("%m-%d %H:%M:%S"))
            if want_lo <= t <= want_hi and marker in h.get("body", ""):
                found = True
        ok &= found
        print(f"{name}: rows {len(hits)} (total {r.get('total')}), took {r.get('took')} ms, "
              f"scan_size {r.get('scan_size')} MB, scan_records {r.get('scan_records')}, wall {wall:.1f} s; "
              f"anon before {before:.0f}, peak {peak_a:.0f} MiB; current peak {peak_c:.0f} MiB; "
              f"forced-run row {'FOUND' if found else 'MISSING'}; hits at {sorted(stamps)}")
        time.sleep(10)
    last = sm.last()
    print(f"end: anon {last[1]:.0f} MiB, oom_kill {last[3]} (start {oom0}), "
          f"overall anon peak {max(s[1] for s in sm.samples):.0f} MiB, samples {len(sm.samples)}")
    if last[3] != oom0:
        ok = False
    sm.close()
    return 0 if ok and not stopped else 1


if __name__ == "__main__":
    sys.exit(main())
