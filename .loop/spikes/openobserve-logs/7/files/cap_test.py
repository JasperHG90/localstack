"""openobserve-logs R4 residual: does Alloy hold both legs inside a hard memory cap?

Local docker only, invented data. Four Alloy v1.19.2 containers run side by
side with the plan's config: each source fans out to loki.write (a fake Loki
push endpoint that answers 204) and to otelcol.receiver.loki -> batch
(timeout 5s, send_batch_max_size 2000) -> otlphttp (stream-name, retry 15m,
queue 1000) into one OpenObserve Enterprise v1.2.0. The four differ only in
the hard cap: 128m, 128m with GOMEMLIMIT=110MiB, 192m, 256m (swap = memory,
restart unless-stopped as Nomad would restart the task).

Each Alloy gets the full 53 lines/s (60/40 nomad/journal), as one node
carrying the whole cluster's rate. Phases on a shared clock:
  a) 8 min normal
  b) 10 min with OpenObserve stopped, then 3 min after the restart
  c) a full replay of 631,408 alloc lines (36 files, ~200 MB) dropped into each
     Alloy's alloc dir (staggered 150 s apart), steady load continuing.
OpenObserve gets 3 GiB here: it is not what is under test.
Lines are counted per Alloy by the host column and a phase tag in the body.
Exit 0 iff the 128m config (with or without GOMEMLIMIT) passes all three:
no OOM kill, no restart, no line lost.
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
from loadgen import _msg, cleanup, start_o2  # noqa: E402
import alloyleg  # noqa: E402

PREFIX, PORT, FGA_PORT, APORT0 = "spkcap", 15592, 18592, 15600
CONFIGS = [("c128", 128, None), ("c128g", 128, "110MiB"), ("c192", 192, None), ("c256", 256, None)]
RATE, NOMAD_SHARE = 53, 0.6
SCALE = float(os.environ.get("SPIKE_SCALE", "1"))  # smoke runs only
NORMAL, OUTAGE, AFTER, STAGGER, TAIL = (int(x * SCALE) for x in (8 * 60, 10 * 60, 3 * 60, 150, 240))
T_OUT, T_BACK = NORMAL, NORMAL + OUTAGE
T_REPLAY0 = T_BACK + AFTER
T_END = T_REPLAY0 + STAGGER * (len(CONFIGS) - 1) + TAIL
REPLAY_FILES, REPLAY_LINES, REPLAY_BYTES = 36, 631408, 200458936
MAX_FILE = 10 * 1024 * 1024
TAG = os.urandom(3).hex()
WORK = tempfile.mkdtemp(prefix="spkcap-", dir="/tmp/claude-1000/spike-logs-cap")
FAKE_LOKI = r"""
import http.server, json
st = {"pushes": 0, "bytes": 0}
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); self.rfile.read(n)
        st["pushes"] += 1; st["bytes"] += n
        self.send_response(204); self.end_headers()
    def do_GET(self):
        b = json.dumps(st).encode(); self.send_response(200); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("0.0.0.0", 3100), H).serve_forever()
"""


def config(host, o2host):
    c = alloyleg.CONFIG
    for s in ("nomad_alloc", "journal"):
        leg = "nomad" if s == "nomad_alloc" else "journal"
        c = c.replace(f"forward_to = [otelcol.receiver.loki.{leg}.receiver]",
                      f"forward_to = [loki.write.default.receiver, otelcol.receiver.loki.{leg}.receiver]")
    c += '\nloki.write "default" {\n  endpoint {\n    url = "http://fakeloki:3100/loki/api/v1/push"\n  }\n}\n'
    leg = alloyleg.LEG.replace('timeout = "5s"', 'timeout = "5s"\n  send_batch_max_size = 2000')
    c += "".join(leg.replace("STREAM", s) for s in ("nomad", "journal"))
    return c.replace("O2HOST", o2host).replace("HOST", host)


def start_alloy(name, net, workdir, host, o2host, token, port, mem_mb, gomem):
    for d in ("etc", "secrets", "nomad", "journal", "stage"):
        os.makedirs(os.path.join(workdir, d), exist_ok=True)
    with open(os.path.join(workdir, "etc", "config.alloy"), "w") as f:
        f.write(config(host, o2host))
    with open(os.path.join(workdir, "secrets", "openobserve_token"), "w") as f:
        f.write(token)
    args = ["docker", "run", "-d", "--name", name, "--network", net, "-p", f"{port}:12345",
            "--memory", f"{mem_mb}m", "--memory-swap", f"{mem_mb}m", "--restart", "unless-stopped",
            "-v", f"{workdir}/etc:/etc/alloy:ro", "-v", f"{workdir}/secrets:/secrets:ro",
            "-v", f"{workdir}/nomad:/nomad/alloc", "-v", f"{workdir}/journal:/var/log/fakejournal"]
    if gomem:
        args += ["-e", f"GOMEMLIMIT={gomem}"]
    sh("docker", "rm", "-f", name, check=False)
    sh(*args, alloyleg.ALLOY, "run", "/etc/alloy/config.alloy", "--server.http.listen-addr=0.0.0.0:12345",
       "--storage.path=/tmp/alloy", "--disable-reporting")


def write_tree(root, rng):
    """REPLAY_LINES invented lines of about REPLAY_BYTES over REPLAY_FILES files of at most 10 MiB."""
    avg = REPLAY_BYTES / REPLAY_LINES
    per_file = -(-REPLAY_LINES // REPLAY_FILES)
    written = wbytes = 0
    allocs = ["%08x-0000-4000-8000-%012x" % (rng.getrandbits(32), rng.getrandbits(48)) for _ in range(9)]
    k = 0
    while written < REPLAY_LINES:
        d = os.path.join(root, allocs[k % 9], "alloc", "logs")
        os.makedirs(d, exist_ok=True)
        name = f"{['webapp', 'worker', 'proxy', 'indexer'][k % 4]}.{['stdout', 'stderr'][(k // 4) % 2]}.{k}"
        size = 0
        with open(os.path.join(d, name), "w") as f:
            for _ in range(min(per_file, REPLAY_LINES - written)):
                tail = f" m={TAG}-r{written}"
                line = _msg(rng, max(20, int(rng.gauss(avg, avg / 3)) - len(tail))) + tail + "\n"
                if size + len(line) > MAX_FILE:
                    break
                f.write(line)
                size += len(line)
                written += 1
        wbytes += size
        k += 1
    return written, wbytes, k


def count(base, host, phase, since_us):
    now = int(time.time() * 1e6)
    out = {}
    for stream in ("nomad", "journal"):
        sql = (f"SELECT count(*) AS n, count(distinct body) AS d FROM \"{stream}\" "
               f"WHERE host = '{host}' AND body LIKE '%m={TAG}-{phase}%'")
        s, b = call(base, "POST", "/api/default/_search?type=logs", ROOT,
                    {"query": {"sql": sql, "start_time": since_us, "end_time": now + 600 * 10**6,
                               "from": 0, "size": 10}})
        try:
            h = json.loads(b)["hits"][0]
            out[stream] = (int(h["n"]), int(h["d"]))
        except Exception:
            out[stream] = (None, f"{s} {b[:160]}")
    return out


def alloy_probe(name):
    try:
        r = _exec(name)
    except subprocess.TimeoutExpired:
        return {}
    return _parse(r, name)


def _exec(name):
    return subprocess.run(["docker", "exec", name, "sh", "-c",
                        "cat /sys/fs/cgroup/memory.peak; grep -E '^anon ' /sys/fs/cgroup/memory.stat;"
                        " grep -E '^oom_kill ' /sys/fs/cgroup/memory.events; grep VmHWM /proc/1/status"],
                          capture_output=True, text=True, timeout=20)


def _parse(r, name):
    m = {}
    lines = r.stdout.split("\n")
    try:
        m["cg_peak"] = int(lines[0]) / 1048576
    except (ValueError, IndexError):
        pass
    for line in lines[1:]:
        p = line.split()
        if p and p[0] == "anon":
            m["anon"] = int(p[1]) / 1048576
        elif p and p[0] == "oom_kill":
            m["oom_kill"] = int(p[1])
        elif p and p[0] == "VmHWM:":
            m["hwm"] = int(p[1]) / 1024
    insp = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}} {{.RestartCount}}", name,
              check=False).split()
    if len(insp) == 3:
        m["running"], m["oomkilled"], m["restarts"] = insp[0], insp[1], int(insp[2])
    return m


def main():
    rng = random.Random(7)
    since_us = int((time.time() - 3600) * 1e6)
    gen = os.path.join(WORK, "gen")
    t = time.time()
    n_rep, b_rep, n_files = write_tree(gen, rng)
    print(f"replay tree: {n_rep} invented lines, {b_rep} bytes, {n_files} files ({time.time() - t:.0f}s)", flush=True)

    base, o2, token = start_o2(PREFIX, PORT, FGA_PORT)
    sh("docker", "update", "--memory", "3g", "--memory-swap", "3g", o2)
    net = f"{PREFIX}-net"
    sh("docker", "rm", "-f", "fakeloki", check=False)
    sh("docker", "run", "-d", "--name", "fakeloki", "--network", net, "-p", "15699:3100",
       "python:3.12-alpine", "python", "-c", FAKE_LOKI)
    events = subprocess.Popen(["docker", "events", "--filter", "event=oom", "--filter", "event=die",
                               "--filter", "event=restart", "--format", "{{.Time}} {{.Action}} {{.Actor.Attributes.name}}"],
                              stdout=subprocess.PIPE, text=True)
    ev_lines = []
    threading.Thread(target=lambda: [ev_lines.append(l.strip()) for l in events.stdout], daemon=True).start()

    files = {}
    for i, (cid, mem_mb, gomem) in enumerate(CONFIGS):
        wd = os.path.join(WORK, cid)
        start_alloy(f"{PREFIX}-{cid}", net, wd, cid, o2, token, APORT0 + i, mem_mb, gomem)
        subprocess.run(["cp", "-al", gen, os.path.join(wd, "stage", "tree")], check=True)
        d = os.path.join(wd, "nomad", "aaaaaaaa-0000-4000-8000-000000000001", "alloc", "logs")
        os.makedirs(d, exist_ok=True)
        files[cid] = {"nomad": [open(os.path.join(d, "webapp.stdout.0"), "a"), open(os.path.join(d, "worker.stderr.0"), "a")],
                      "journal": open(os.path.join(wd, "journal", "fake.log"), "a")}
    time.sleep(15)
    for cid, _, _ in CONFIGS:
        alloyleg.logs_tail(f"{PREFIX}-{cid}", ["level=error"], 3)

    samples = {cid: [] for cid, _, _ in CONFIGS}
    state = {"phase": "a", "stop": False, "replayed": {}}
    start = time.time()

    def sampler():
        k = 0
        while not state["stop"]:
            t0 = time.time()
            for i, (cid, _, _) in enumerate(CONFIGS):
                m = alloy_probe(f"{PREFIX}-{cid}")
                m["stats"] = alloyleg.alloy_mem_mib(f"{PREFIX}-{cid}") if k % 5 == 0 else None
                am = alloyleg.metrics(APORT0 + i)
                m.update({"t": int(t0 - start), "phase": state["phase"], "sent": am.get("sent"),
                          "queue": am.get("queue"), "enqueue_failed": am.get("enqueue_failed"),
                          "send_failed": am.get("send_failed")})
                samples[cid].append(m)
                if k % 10 == 0:
                    print(f"  {cid}:", {x: (round(v, 1) if isinstance(v, float) else v) for x, v in m.items()}, flush=True)
            k += 1
            time.sleep(max(0, 3 - (time.time() - t0)))

    threading.Thread(target=sampler, daemon=True).start()
    seq = 0
    written = {cid: {} for cid, _, _ in CONFIGS}
    while time.time() - start < T_END:
        t0 = time.time()
        el = t0 - start
        if state["phase"] == "a" and el >= T_OUT:
            print(f"t={el:.0f}s stopping OpenObserve", flush=True)
            sh("docker", "stop", o2)
            state["phase"] = "b"
        elif state["phase"] == "b" and el >= T_BACK:
            print(f"t={el:.0f}s starting OpenObserve", flush=True)
            sh("docker", "start", o2)
            wait_http(f"{base}/healthz", "openobserve", o2)
            print(f"t={time.time() - start:.0f}s OpenObserve healthy", flush=True)
            state["phase"] = "b2"
        elif state["phase"] == "b2" and el >= T_REPLAY0:
            state["phase"] = "c"
        if state["phase"] == "c":
            for i, (cid, _, _) in enumerate(CONFIGS):
                if cid not in state["replayed"] and el >= T_REPLAY0 + i * STAGGER:
                    wd = os.path.join(WORK, cid)
                    for a in os.listdir(os.path.join(wd, "stage", "tree")):
                        os.rename(os.path.join(wd, "stage", "tree", a), os.path.join(wd, "nomad", a))
                    state["replayed"][cid] = int(el)
                    print(f"t={el:.0f}s replay dropped into {cid}", flush=True)
        tag = {"b2": "b"}.get(state["phase"], state["phase"])
        due = int(RATE * (time.time() - start)) - seq
        for _ in range(max(0, due)):
            seq += 1
            stream = "nomad" if rng.random() < NOMAD_SHARE else "journal"
            line = _msg(rng, max(40, int(rng.gauss(220, 80)))) + f" m={TAG}-{tag}{stream[0]}{seq}\n"
            pick = rng.randrange(2)
            for cid, fs in files.items():
                (fs["nomad"][pick] if stream == "nomad" else fs["journal"]).write(line)
                written[cid].setdefault((tag, stream), 0)
                written[cid][(tag, stream)] += 1
        for fs in files.values():
            for f in fs["nomad"] + [fs["journal"]]:
                f.flush()
        time.sleep(max(0, 1 - (time.time() - t0)))
    print(f"t={time.time() - start:.0f}s load stopped; written per Alloy: {written[CONFIGS[0][0]]}", flush=True)

    def want(cid, ph):
        w = {s: written[cid].get((ph, s), 0) for s in ("nomad", "journal")}
        if ph == "c":
            w["nomad"] += n_rep
        return w

    def found(cid, ph):
        got = count(base, cid, ph, since_us)
        if ph == "c":
            rep = count(base, cid, "r", since_us)
            got = {s: (got[s][0] + rep[s][0], got[s][1] + rep[s][1])
                   if isinstance(got[s][1], int) and isinstance(rep[s][1], int) else (None, "err") for s in got}
        return got

    res = {}
    for k in range(40):
        res = {cid: {ph: found(cid, ph) for ph in ("a", "b", "c")} for cid, _, _ in CONFIGS}
        done = all(isinstance(res[c][p][s][1], int) and res[c][p][s][1] >= want(c, p)[s]
                   for c, _, _ in CONFIGS for p in "abc" for s in ("nomad", "journal"))
        if k % 3 == 0 or done:
            print(f"drain {k}:", {c: {p: res[c][p] for p in "abc"} for c in res}, flush=True)
        if done:
            break
        time.sleep(10)
    state["stop"] = True
    time.sleep(4)
    print("fake Loki:", call("http://127.0.0.1:15699", "GET", "/stats"), flush=True)
    print("docker events:", ev_lines, flush=True)
    events.terminate()

    passes = {}
    for i, (cid, mem_mb, gomem) in enumerate(CONFIGS):
        sm = samples[cid]
        last = alloy_probe(f"{PREFIX}-{cid}")
        am = alloyleg.metrics(APORT0 + i)
        alloyleg.logs_tail(f"{PREFIX}-{cid}", ["level=error", "level=warn"], 4)
        dies = [e for e in ev_lines if e.endswith(f" {PREFIX}-{cid}") and (" oom " in e or " die " in e)]
        print(f"== {cid}: cap {mem_mb}m GOMEMLIMIT {gomem}", flush=True)
        verdict = []
        for ph, until in (("a", T_OUT), ("b", T_REPLAY0), ("c", 10**9)):
            ps = [x for x in sm if x["t"] < until]
            peak_hwm = max((x.get("hwm") or 0) for x in ps)
            peak_cg = max((x.get("cg_peak") or 0) for x in ps)
            peak_anon = max((x.get("anon") or 0) for x in ps)
            restarts = max((x.get("restarts") or 0) for x in ps)
            ooms = max((x.get("oom_kill") or 0) for x in ps)
            maxq = max((x.get("queue") or 0) for x in ps)
            w, g = want(cid, ph), res[cid][ph]
            lost = {s: w[s] - (g[s][1] if isinstance(g[s][1], int) else 0) for s in w}
            dup = {s: (g[s][0] - g[s][1]) if isinstance(g[s][1], int) else None for s in w}
            ok = restarts == 0 and ooms == 0 and all(v <= 0 for v in lost.values())
            verdict.append(ok)
            print(f"  phase {ph} (cumulative to t<{until if until < 10**9 else 'end'}): {'PASS' if ok else 'FAIL'}"
                  f" restarts {restarts} oom_kill {ooms} | Alloy VmHWM {peak_hwm:.0f} MiB, cgroup memory.peak"
                  f" {peak_cg:.0f} MiB, anon max {peak_anon:.0f} MiB, max queued batches {maxq:.0f}"
                  f" | written {w} found(n,distinct) {g} lost {lost} dup {dup}", flush=True)
        print(f"  final: {last}; OOM/die events {dies}; enqueue_failed {am.get('enqueue_failed')},"
              f" send_failed {am.get('send_failed')}, sent {am.get('sent')}", flush=True)
        passes[cid] = all(verdict)
    print("passes:", passes, flush=True)
    ok = passes["c128"] or passes["c128g"]
    print("R4 residual does not hold: 128m passes all three" if ok else "R4 residual holds: 128m fails", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        for cid, _, _ in CONFIGS:
            sh("docker", "rm", "-f", f"{PREFIX}-{cid}", check=False)
        sh("docker", "rm", "-f", "fakeloki", check=False)
        cleanup(PREFIX)
        subprocess.run(["rm", "-rf", WORK])
    sys.exit(rc)
