"""openobserve-logs R2, local docker only, invented data.

Five Alloy v1.19.2 containers with the plan's exact OpenObserve leg (see
alloyleg.py) share ~53 lines/s of invented alloc-style and journal-style
lines, 60/40, appended to files once a second. Phases: 8 min normal, 10 min
with OpenObserve stopped, 8 min after the restart, then a drain wait. Records
OpenObserve's memory (docker stats, VmRSS, VmHWM) and CPU, and Alloy's request
(batch) rate, and counts every written line in OpenObserve at the end.
Exit 0 iff OpenObserve's memory stays under 800 MiB in every sample and
every written line is found exactly once or more (no loss).
"""

import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, call, sh, wait_http  # noqa: E402
from loadgen import _msg, cleanup, mem, start_o2  # noqa: E402
import alloyleg  # noqa: E402

PREFIX, PORT, FGA_PORT, ALLOY_PORT0 = "spkr2a", 15472, 18472, 15480
N_ALLOY = 5
RATE = 53
NOMAD_SHARE = 0.6
NORMAL, OUTAGE, AFTER = 8 * 60, 10 * 60, 8 * 60
TAG = os.urandom(3).hex()
WORK = tempfile.mkdtemp(prefix="spkr2a-", dir="/tmp/claude-1000/spike-logs-r24")


def cpu(o2):
    s = sh("docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}", o2, check=False).strip()
    try:
        return float(s.rstrip("%"))
    except ValueError:
        return None


def sidecar():
    sh("docker", "rm", "-f", f"{PREFIX}-side", check=False)
    sh("docker", "run", "-d", "--name", f"{PREFIX}-side", "--pid", f"container:{PREFIX}-o2",
       "-v", f"{PREFIX}-data:/data:ro", "alpine:3.20", "sleep", "infinity")


def count(base, stream, since_us):
    now = int(time.time() * 1e6)
    sql = f"SELECT count(*) AS n, count(distinct body) AS d FROM \"{stream}\" WHERE body LIKE '%m={TAG}-%'"
    s, b = call(base, "POST", "/api/default/_search?type=logs", ROOT,
                {"query": {"sql": sql, "start_time": since_us, "end_time": now + 600 * 10**6,
                           "from": 0, "size": 10}})
    try:
        h = json.loads(b)["hits"][0]
        return int(h["n"]), int(h["d"])
    except Exception:
        return None, f"{s} {b[:200]}"


def main():
    rng = random.Random(11)
    since_us = int((time.time() - 3600) * 1e6)
    base, o2, token = start_o2(PREFIX, PORT, FGA_PORT)
    net = f"{PREFIX}-net"
    idle = mem(o2)
    print("idle:", idle, "cpu%", cpu(o2), flush=True)
    files = []
    for i in range(N_ALLOY):
        ndir, jdir = alloyleg.start(f"{PREFIX}-alloy{i}", net, os.path.join(WORK, f"a{i}"), f"node{i}",
                                    o2, token, ALLOY_PORT0 + i)
        allocs = ["%08x-0000-4000-8000-%012x" % (rng.getrandbits(32), rng.getrandbits(48)) for _ in range(2)]
        paths = []
        for a, task, st in ((allocs[0], "webapp", "stdout"), (allocs[1], "worker", "stderr")):
            d = os.path.join(ndir, a, "alloc", "logs")
            os.makedirs(d, exist_ok=True)
            paths.append(open(os.path.join(d, f"{task}.{st}.0"), "a"))
        files.append({"nomad": paths, "journal": open(os.path.join(jdir, "fake.log"), "a")})
    time.sleep(15)
    for i in range(N_ALLOY):
        alloyleg.logs_tail(f"{PREFIX}-alloy{i}", ["level=error"], 3)

    written = {"nomad": 0, "journal": 0}
    written_by_phase = {}
    samples = []
    seq = 0
    start = time.time()
    total = NORMAL + OUTAGE + AFTER
    state = {"phase": "normal", "stop": False}

    def sampler():
        k = 0
        while not state["stop"]:
            t0 = time.time()
            phase = state["phase"]
            m = mem(o2) if phase != "outage" else {}
            m["cpu"] = cpu(o2) if phase != "outage" else None
            m["t"], m["phase"] = int(t0 - start), phase
            am = [alloyleg.metrics(ALLOY_PORT0 + i) for i in range(N_ALLOY)]
            m["batches"] = sum(a.get("batches", 0) for a in am)
            m["sent"] = sum(a.get("sent", 0) for a in am)
            m["queue"] = sum(a.get("queue", 0) for a in am)
            m["alloy_mib_max"] = max((alloyleg.alloy_mem_mib(f"{PREFIX}-alloy{i}") or 0) for i in range(N_ALLOY))
            samples.append(m)
            if k % 6 == 0:
                print("sample:", m, flush=True)
            k += 1
            time.sleep(max(0, 10 - (time.time() - t0)))

    th = threading.Thread(target=sampler, daemon=True)
    th.start()
    while time.time() - start < total:
        t0 = time.time()
        el = t0 - start
        if state["phase"] == "normal" and el >= NORMAL:
            state["phase"] = "outage"
            print(f"t={el:.0f}s stopping OpenObserve", flush=True)
            sh("docker", "stop", o2)
        elif state["phase"] == "outage" and el >= NORMAL + OUTAGE:
            print(f"t={el:.0f}s starting OpenObserve", flush=True)
            sh("docker", "start", o2)
            wait_http(f"{base}/healthz", "openobserve", o2)
            sidecar()
            state["phase"] = "after"
            print(f"t={time.time() - start:.0f}s OpenObserve healthy", flush=True)
        phase = state["phase"]
        due = int(RATE * (time.time() - start)) - seq
        for _ in range(max(0, due)):
            seq += 1
            i = seq % N_ALLOY
            stream = "nomad" if rng.random() < NOMAD_SHARE else "journal"
            line = _msg(rng, max(40, int(rng.gauss(220, 80)))) + f" m={TAG}-{stream[0]}{seq}"
            f = rng.choice(files[i]["nomad"]) if stream == "nomad" else files[i]["journal"]
            f.write(line + "\n")
            written[stream] += 1
            written_by_phase[phase] = written_by_phase.get(phase, 0) + 1
        for fs in files:
            for f in fs["nomad"] + [fs["journal"]]:
                f.flush()
        time.sleep(max(0, 1 - (time.time() - t0)))
    state["stop"] = True
    th.join()
    elapsed = time.time() - start
    for fs in files:
        for f in fs["nomad"] + [fs["journal"]]:
            f.close()
    print(f"written over {elapsed:.0f}s: {written}, by phase {written_by_phase},"
          f" {sum(written.values()) / elapsed:.1f} lines/s", flush=True)

    got = {}
    for k in range(40):
        got = {s: count(base, s, since_us) for s in ("nomad", "journal")}
        am = [alloyleg.metrics(ALLOY_PORT0 + i) for i in range(N_ALLOY)]
        q = sum(a.get("queue", 0) for a in am)
        m = mem(o2)
        m["cpu"], m["t"], m["phase"] = cpu(o2), int(time.time() - start), "drain"
        samples.append(m)
        if k % 3 == 0:
            print("drain:", got, "queue", q, "mem", m, flush=True)
        if all(got[s][1] == written[s] for s in written if isinstance(got[s][1], int)) and \
                all(isinstance(got[s][1], int) for s in written):
            break
        time.sleep(10)
    print("found in OpenObserve (count, distinct):", got, "written:", written, flush=True)
    am = [alloyleg.metrics(ALLOY_PORT0 + i) for i in range(N_ALLOY)]
    print("alloy counters:", am, flush=True)
    for i in range(N_ALLOY):
        alloyleg.logs_tail(f"{PREFIX}-alloy{i}", ["level=error", "level=warn"], 3)

    def stat(phase_names, key):
        v = [x[key] for x in samples if x.get("phase") in phase_names and x.get(key) is not None]
        return (min(v), sorted(v)[len(v) // 2], max(v)) if v else None

    normal = [x for x in samples if x["phase"] == "normal" and x["t"] >= 120]
    if normal:
        dt = normal[-1]["t"] - normal[0]["t"]
        rate = (normal[-1]["batches"] - normal[0]["batches"]) / dt if dt else 0
        lps = (normal[-1]["sent"] - normal[0]["sent"]) / dt if dt else 0
        print(f"normal phase: {rate:.2f} OTLP requests/s across {N_ALLOY} Alloys, {lps:.1f} lines/s sent,"
              f" {lps / rate if rate else 0:.1f} lines per request", flush=True)
    for ph in (("normal",), ("after",), ("drain",)):
        print(ph[0], "docker stats MiB (min, median, max):", stat(ph, "stats_mib"),
              "VmRSS:", stat(ph, "VmRSS"), "VmHWM:", stat(ph, "VmHWM"), "cpu%:", stat(ph, "cpu"), flush=True)
    print("Alloy max MiB per container over the run:", max(x.get("alloy_mib_max", 0) or 0 for x in samples),
          "; max queued batches:", max(x.get("queue", 0) for x in samples), flush=True)
    peak = max(max(x.get("stats_mib", 0) or 0, x.get("VmHWM", 0) or 0) for x in samples)
    final = mem(o2)
    oom = final.get("oomkilled") != "false"
    lost = {s: written[s] - (got[s][1] if isinstance(got[s][1], int) else 0) for s in written}
    dup = {s: (got[s][0] - got[s][1]) if isinstance(got[s][1], int) else None for s in written}
    print(f"peak OpenObserve memory {peak:.0f} MiB, oomkilled {final.get('oomkilled')}, lost {lost},"
          f" duplicates {dup}", flush=True)
    ok = peak < 800 and not oom and all(v == 0 for v in lost.values())
    print("R2 does not hold: under 800 MiB, no line lost" if ok else "R2 holds (memory or loss)", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        for i in range(N_ALLOY):
            sh("docker", "rm", "-f", f"{PREFIX}-alloy{i}", check=False)
        cleanup(PREFIX)
        subprocess.run(["rm", "-rf", WORK])
    sys.exit(rc)
