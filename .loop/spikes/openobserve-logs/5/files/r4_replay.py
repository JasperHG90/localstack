"""openobserve-logs R4, read-only cluster measurement then local docker replay, invented data.

1. Measures, read-only over ssh, how many alloc-log lines and bytes the ubuntu
   node holds under the Nomad data_dir (/opt/nomad/data, from
   bootstrap/roles/nomad_*/templates/nomad.hcl.j2), and where that node ranks
   by Loki's 24 h nomad byte volume per host. Prints counts only.
2. Writes that many invented lines (same total bytes, spread over the same
   number of files, at most 10 MiB each, Nomad's rotation size) into a fresh
   Alloy v1.19.2 with the plan's OpenObserve leg, which reads them from the
   start as a node that lost its positions would, stamps them with the read
   time, and ships them to OpenObserve Enterprise v1.2.0 (1024m, production env).
3. Records OpenObserve's peak memory until every line is found or ingest stalls.
Exit 0 iff peak memory (VmHWM and docker stats) stays under 900 MiB with no OOM.
"""

import json
import os
import random
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, call, sh  # noqa: E402
from loadgen import _msg, cleanup, mem, start_o2  # noqa: E402
import alloyleg  # noqa: E402

PREFIX, PORT, FGA_PORT, ALLOY_PORT = "spkr4a", 15492, 18492, 15499
SSH = ["ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
       "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR",
       "raspberry@192.168.2.47"]
REMOTE = r"""
sudo -n true || { echo "SUDO refused"; exit 3; }
echo files $(sudo -n find /opt/nomad/data/alloc -path '*alloc/logs/*' -type f | wc -l)
echo allocs $(sudo -n ls /opt/nomad/data/alloc | wc -l)
echo lines_bytes $(sudo -n find /opt/nomad/data/alloc -path '*alloc/logs/*' -type f -print0 | sudo -n xargs -0 -r cat | wc -lc)
echo max_file $(sudo -n find /opt/nomad/data/alloc -path '*alloc/logs/*' -type f -printf '%s\n' | sort -n | tail -1)
H=$(hostname)
curl -s -G localhost:3100/loki/api/v1/query --data-urlencode 'query=sum by (host) (bytes_over_time({job="nomad"}[24h]))' > /tmp/spk_r4.json
python3 - "$H" <<'EOF'
import json, sys
r = json.load(open("/tmp/spk_r4.json"))["data"]["result"]
v = sorted((float(x["value"][1]), x["metric"].get("host") == sys.argv[1]) for x in r)[::-1]
print("loki_24h_bytes_desc", " ".join(str(int(b)) for b, _ in v))
print("this_node_rank", [i for i, (_, me) in enumerate(v, 1) if me])
EOF
rm -f /tmp/spk_r4.json
"""
TAG = os.urandom(3).hex()
WORK = tempfile.mkdtemp(prefix="spkr4a-", dir="/tmp/claude-1000/spike-logs-r24")
MAX_FILE = 10 * 1024 * 1024


def measure():
    r = subprocess.run(SSH + ["sh", "-s"], input=REMOTE, capture_output=True, text=True, timeout=300)
    print("cluster measurement (exit %d):" % r.returncode, r.stdout.strip(), r.stderr.strip()[-300:], sep="\n", flush=True)
    if r.returncode:
        sys.exit("measurement failed")
    kv = {l.split()[0]: l.split()[1:] for l in r.stdout.splitlines() if l.strip()}
    return int(kv["files"][0]), int(kv["lines_bytes"][0]), int(kv["lines_bytes"][1])


def count(base, since_us):
    now = int(time.time() * 1e6)
    sql = f"SELECT count(*) AS n FROM \"nomad\" WHERE body LIKE '%m={TAG}-%'"
    s, b = call(base, "POST", "/api/default/_search?type=logs", ROOT,
                {"query": {"sql": sql, "start_time": since_us, "end_time": now + 600 * 10**6,
                           "from": 0, "size": 10}})
    try:
        return int(json.loads(b)["hits"][0]["n"])
    except Exception:
        return None


def write_tree(ndir, n_files, n_lines, n_bytes, rng):
    """n_lines invented lines of about n_bytes total over n_files files of at most 10 MiB."""
    avg = n_bytes / n_lines
    per_file = -(-n_lines // n_files)
    written = wbytes = 0
    allocs = ["%08x-0000-4000-8000-%012x" % (rng.getrandbits(32), rng.getrandbits(48)) for _ in range(9)]
    for k in range(n_files):
        d = os.path.join(ndir, allocs[k % len(allocs)], "alloc", "logs")
        os.makedirs(d, exist_ok=True)
        task = ["webapp", "worker", "proxy", "indexer"][k % 4]
        st = ["stdout", "stderr"][(k // 4) % 2]
        size = 0
        with open(os.path.join(d, f"{task}.{st}.{k}"), "w") as f:
            for _ in range(min(per_file, n_lines - written)):
                tail = f" m={TAG}-{written}"
                line = _msg(rng, max(20, int(rng.gauss(avg, avg / 3)) - len(tail))) + tail + "\n"
                if size + len(line) > MAX_FILE:
                    break
                f.write(line)
                size += len(line)
                written += 1
                wbytes += len(line)
    while written < n_lines:  # rounding left lines over: one more file
        d = os.path.join(ndir, allocs[0], "alloc", "logs")
        with open(os.path.join(d, f"extra.stdout.{written}"), "w") as f:
            size = 0
            while written < n_lines and size < MAX_FILE:
                line = _msg(rng, int(avg)) + f" m={TAG}-{written}\n"
                f.write(line)
                size += len(line)
                written += 1
                wbytes += len(line)
    return written, wbytes


def main():
    rng = random.Random(5)
    n_files, n_lines, n_bytes = measure()
    since_us = int((time.time() - 3600) * 1e6)
    base, o2, token = start_o2(PREFIX, PORT, FGA_PORT)
    print("idle:", mem(o2), flush=True)
    workdir = os.path.join(WORK, "a")
    os.makedirs(os.path.join(workdir, "nomad"), exist_ok=True)
    written, wbytes = write_tree(os.path.join(workdir, "nomad"), n_files, n_lines, n_bytes, rng)
    print(f"wrote {written} invented lines, {wbytes} bytes, into {n_files}+ files", flush=True)
    t0 = time.time()
    alloyleg.start(f"{PREFIX}-alloy", f"{PREFIX}-net", workdir, "node0", o2, token, ALLOY_PORT)
    samples, last, stall = [], -1, 0
    while time.time() - t0 < 1500:
        m = mem(o2)
        am = alloyleg.metrics(ALLOY_PORT)
        m.update({"t": int(time.time() - t0), "sent": am.get("sent"), "batches": am.get("batches"),
                  "send_failed": am.get("send_failed"), "enqueue_failed": am.get("enqueue_failed"),
                  "queue": am.get("queue"), "alloy_mib": alloyleg.alloy_mem_mib(f"{PREFIX}-alloy")})
        samples.append(m)
        if len(samples) % 6 == 1:
            m["found"] = count(base, since_us)
            print("sample:", m, flush=True)
            if m["found"] is not None and m["found"] >= written:
                break
            if m["found"] == last:
                stall += 1
                if stall >= 6:
                    print("ingest stalled", flush=True)
                    break
            else:
                stall = 0
            last = m["found"] if m["found"] is not None else last
        if m.get("running") != "true":
            print("OpenObserve not running:", m, flush=True)
            break
        time.sleep(5)
    found = count(base, since_us)
    print(f"found {found} of {written} after {time.time() - t0:.0f}s", flush=True)
    alloyleg.logs_tail(f"{PREFIX}-alloy", ["level=error", "level=warn"], 5)
    sent = [x for x in samples if x.get("sent")]
    if len(sent) > 1:
        done = next((x for x in sent if x["sent"] >= written), sent[-1])
        print(f"Alloy sent {done['sent']:.0f} lines in {done['t']}s ({done['sent'] / max(done['t'], 1):.0f} lines/s),"
              f" {done['batches']:.0f} batches, send_failed {sent[-1].get('send_failed')},"
              f" enqueue_failed {sent[-1].get('enqueue_failed')}", flush=True)
    final = mem(o2)
    hwm = max([x.get("VmHWM", 0) or 0 for x in samples + [final]])
    st = max([x.get("stats_mib", 0) or 0 for x in samples + [final]])
    print(f"OpenObserve peak: VmHWM {hwm:.0f} MiB, docker stats {st:.0f} MiB, VmRSS max "
          f"{max(x.get('VmRSS', 0) or 0 for x in samples):.0f} MiB; Alloy max "
          f"{max(x.get('alloy_mib') or 0 for x in samples):.0f} MiB; final {final}", flush=True)
    oom = final.get("oomkilled") != "false" or final.get("running") != "true"
    ok = hwm < 900 and st < 900 and not oom
    print("R4 does not hold: replay peak under 900 MiB" if ok else "R4 holds: replay peak at or over 900 MiB or OOM",
          flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        sh("docker", "rm", "-f", f"{PREFIX}-alloy", check=False)
        cleanup(PREFIX)
        subprocess.run(["rm", "-rf", WORK])
    sys.exit(rc)
