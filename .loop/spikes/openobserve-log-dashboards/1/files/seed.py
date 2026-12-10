"""Seeds streams nomad and journal through Alloy's real sources (invented data).

The journald and Nomad task-log sections are cut verbatim from
deployments/infrastructure/services/alloy.hcl (read from the current
directory, the spike's worktree of HEAD); only forward_to and the node name
template are replaced. loki.source.journal reads a real journal file written
by systemd-journal-remote, so __journal__systemd_unit, __journal__hostname and
__journal_priority_keyword come from journald's own fields.
"""

import os
import random
import re
import time

import logviews as lv

ERR_RE = re.compile(r"(?i)\b(error|exception|traceback|panic|fatal)\b")
NOMAD_MSGS = [
    "GET /healthz 200 3ms", "request handled user=u17 status=200", "ERROR upstream timed out",
    "Traceback (most recent call last):", "panic: runtime error: index out of range",
    "no errors found in 3 files", "terrorist detection disabled", "level=info msg=exceptional latency",
    "fatal: not a git repository", "java.lang.IllegalStateException: bad", "Exception in thread main",
    "no_error_here", "warning: disk 81% full", "error=nil ok", "Fatal Error occurred",
]
JOURNAL_MSGS = [
    "Started Session 4 of user ops.", "Failed to start demo-b.service: error code 3",
    "kernel: Out of memory: Killed process 4242", "Stopped Docker container", "panic in handler",
    "Reloading.", "fatal signal 11", "some errors were ignored",
]
UNITS = ["nomad.service", "consul.service", "docker.service", "vault.service", None]


def alloy_sections(o2):
    text = open("deployments/infrastructure/services/alloy.hcl").read()
    start = text.index("// ---- journald ----")
    end = text.index("// ---- OTLP traces ----")
    body = "\n".join(l[8:] if l.startswith("        ") else l for l in text[start:end].splitlines())
    jpos = body.index('loki.source.journal "journal"')
    fpos = body.index('loki.source.file "nomad_alloc"')
    j, f = body[jpos:fpos], body[fpos:]
    assert j.count("forward_to = [loki.write.default.receiver]") == 1
    assert f.count("forward_to = [loki.write.default.receiver]") == 1
    j = j.replace("forward_to = [loki.write.default.receiver]",
                  "forward_to = [otelcol.receiver.loki.journal.receiver]")
    f = f.replace("forward_to = [loki.write.default.receiver]",
                  "forward_to = [otelcol.receiver.loki.nomad.receiver]")
    return body[:jpos] + j + f, lv.legs(o2, "nomad", "journal")


def seed(base, net, o2, token, prefix, work, port0, rng=None):
    """Two nodes; returns dict of what was written (for the checks)."""
    rng = rng or random.Random(5)
    now = time.time()
    written = {"nomad": [], "journal": []}
    sections, legs = alloy_sections(o2)
    tasks = [("web", "stdout"), ("bifrost-proxy", "stdout"), ("bifrost-worker", "stderr"), ("api", "stderr")]
    for i, node in enumerate(("node1", "node2")):
        nwork = os.path.join(work, node)
        entries = []
        for k in range(60):
            ts = now - 1200 + k * 19.5 + i
            unit = UNITS[k % len(UNITS)]
            msg = JOURNAL_MSGS[(k + i) % len(JOURNAL_MSGS)] + f" #{node}-{k}"
            e = {"__REALTIME_TIMESTAMP": int(ts * 1e6), "__MONOTONIC_TIMESTAMP": 1000 + k,
                 "_BOOT_ID": "0123456789abcdef0123456789abcde%d" % i, "_HOSTNAME": f"{node}-fqdn",
                 "SYSLOG_IDENTIFIER": (unit or "kernel").split(".")[0], "MESSAGE": msg}
            if unit:
                e["_SYSTEMD_UNIT"] = unit
            if k % 13 != 7:
                e["PRIORITY"] = str([3, 4, 6, 6, 7][k % 5])
            entries.append(e)
            written["journal"].append({"ts": ts, "host": node, "unit": unit, "body": msg,
                                       "has_priority": "PRIORITY" in e})
        jdir = lv.write_journal(nwork, entries)
        for t, (task, st) in enumerate(tasks):
            alloc = "%08x-0000-4000-8000-%012x" % (rng.getrandbits(32), rng.getrandbits(48))
            d = os.path.join(nwork, "nomad", alloc, "alloc", "logs")
            os.makedirs(d, exist_ok=True)
            lines = [NOMAD_MSGS[(j + t + i) % len(NOMAD_MSGS)] + f" #{node}-{task}-{j}" for j in range(30)]
            with open(os.path.join(d, f"{task}.{st}.0"), "w") as fh:
                fh.write("\n".join(lines) + "\n")
            for ln in lines:
                written["nomad"].append({"host": node, "task": task, "alloc_id": alloc, "stream": st, "body": ln})
        cfg = sections.replace('{{ env "node.unique.name" }}', node) + legs
        assert "{{" not in cfg
        lv.start_alloy(f"{prefix}-alloy-{node}", net, nwork, cfg, token, port0 + i,
                       mounts=[f"{jdir}:/run/log/journal:ro", f"{nwork}/nomad:/nomad/alloc:ro"])
    return written


def wait_seeded(base, written, start_us):
    n = lv.wait_count(base, "nomad", len(written["nomad"]), start_us)
    j = lv.wait_count(base, "journal", len(written["journal"]), start_us)
    return n, j
