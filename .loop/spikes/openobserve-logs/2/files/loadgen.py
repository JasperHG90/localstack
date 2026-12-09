"""Invented log lines and OpenObserve setup shared by the R2 and R3 spikes (local docker only)."""

import base64
import json
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import O2_ENT, ROOT, call, sh, start_pg_fga, wait_http  # noqa: E402

HOSTS = ["nodea", "nodeb", "nodec", "noded", "nodee"]
TASKS = ["webapp", "worker", "proxy", "indexer", "scheduler", "cachebox", "gateway", "sidecar"]
UNITS = ["nomad.service", "consul.service", "podman.service", "sshd.service", "systemd-logind.service",
         "cron.service", "kernel", "vault.service"]
LEVELS = ["info", "info", "info", "warning", "error", "debug"]
WORDS = ("request handled path user status bytes latency upstream retry connect closed queue "
         "batch flush commit index shard lease renew token expire cache miss hit worker pool "
         "alloc task restart health check passed failed timeout session").split()


def _msg(rng, target):
    parts = [f"{time.strftime('%Y-%m-%dT%H:%M:%S')}Z", rng.choice(["INFO", "WARN", "DEBUG", "ERROR"])]
    n = len(" ".join(parts))
    while n < target:
        w = rng.choice(WORDS)
        if rng.random() < 0.3:
            w += f"={rng.randint(0, 99999)}"
        parts.append(w)
        n += len(w) + 1
    return " ".join(parts)


def nomad_rec(rng, ts_us):
    return {"_timestamp": ts_us, "host": rng.choice(HOSTS), "task": rng.choice(TASKS),
            "alloc_id": "%08x-%04x-%04x-%04x-%012x" % tuple(rng.getrandbits(b) for b in (32, 16, 16, 16, 48)),
            "stream": rng.choice(["stdout", "stdout", "stderr"]),
            "message": _msg(rng, max(40, int(rng.gauss(220, 80))))}


def journal_rec(rng, ts_us):
    h = rng.choice(HOSTS)
    return {"_timestamp": ts_us, "host": h, "nodename": h, "unit": rng.choice(UNITS),
            "level": rng.choice(LEVELS), "message": _msg(rng, max(40, int(rng.gauss(220, 80))))}


def post(base, path, token, body, timeout=60):
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method="POST")
    req.add_header("Authorization", "Basic " + base64.b64encode(f"alloy:{token}".encode()).decode())
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(), len(data)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), len(data)
    except Exception as e:
        return None, repr(e), len(data)


def start_o2(prefix, port, fga_port):
    net, pg, fga, o2 = f"{prefix}-net", f"{prefix}-pg", f"{prefix}-fga", f"{prefix}-o2"
    cleanup(prefix)
    sh("docker", "network", "create", net)
    start_pg_fga(net, pg, fga, fga_port)
    # The production env (openobserve.hcl) except: local disk instead of the
    # SeaweedFS bucket, and telemetry off so the spike sends nothing home.
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
           "ZO_LOCAL_MODE": "true", "ZO_LOCAL_MODE_STORAGE": "disk", "ZO_DATA_DIR": "/data/",
           "ZO_COMPACT_DATA_RETENTION_DAYS": "30", "ZO_DISK_CACHE_MAX_SIZE": "4096",
           "ZO_TELEMETRY": "false", "O2_OPENFGA_ENABLED": "true",
           "O2_OPENFGA_BASE_URL": f"http://{fga}:8080"}
    args = ["docker", "run", "-d", "--name", o2, "--network", net, "-p", f"{port}:5080",
            "--memory", "1024m", "--memory-swap", "1024m", "--cpus", "2"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh("docker", "volume", "create", f"{prefix}-data")
    args += ["-v", f"{prefix}-data:/data"]
    sh(*args, O2_ENT)
    # The image has no shell, so a sidecar sharing its PID namespace and data
    # volume reads /proc/1/status and runs du.
    sh("docker", "run", "-d", "--name", f"{prefix}-side", "--pid", f"container:{o2}",
       "-v", f"{prefix}-data:/data:ro", "alpine:3.20", "sleep", "infinity")
    base = f"http://127.0.0.1:{port}"
    wait_http(f"{base}/healthz", "openobserve", o2)
    time.sleep(5)
    s, b = call(base, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    s, b = call(base, "GET", "/api/default/ingestion-tokens", ROOT)
    token = next(t["token"] for t in json.loads(b)["data"] if t.get("name") == "alloy")
    assert token.startswith("o2oi_"), token[:5]
    return base, o2, token


def cleanup(prefix):
    for c in ("side", "o2", "fga", "pg"):
        sh("docker", "rm", "-f", f"{prefix}-{c}", check=False)
    sh("docker", "network", "rm", f"{prefix}-net", check=False)
    sh("docker", "volume", "rm", f"{prefix}-data", check=False)


def mem(o2):
    """docker stats usage, VmRSS and VmHWM of PID 1 (MiB), running, OOMKilled."""
    out = {}
    s = sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", o2, check=False).strip()
    v = s.split("/")[0].strip() if s else ""
    mult = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "B": 1 / 1048576}
    for u, m in mult.items():
        if v.endswith(u) and v[:-len(u)].replace(".", "").isdigit():
            out["stats_mib"] = float(v[:-len(u)]) * m
            break
    side = o2[:-2] + "side"
    st = sh("docker", "exec", side, "cat", "/proc/1/status", check=False)
    for line in st.splitlines():
        k, _, val = line.partition(":")
        if k in ("VmRSS", "VmHWM") and val.split():
            out[k] = int(val.split()[0]) / 1024
    insp = sh("docker", "inspect", "-f", "{{.State.Running}} {{.State.OOMKilled}} {{.RestartCount}}", o2,
              check=False).split()
    out["running"], out["oomkilled"] = (insp + ["?", "?"])[:2]
    return out


def du_mib(o2, path):
    s = sh("docker", "exec", o2[:-2] + "side", "du", "-sk", path, check=False).split()
    return int(s[0]) / 1024 if s and s[0].isdigit() else None
