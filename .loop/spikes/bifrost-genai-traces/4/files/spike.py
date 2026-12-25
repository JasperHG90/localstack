"""Does an otel `plugins` entry added to config.json turn on Bifrost 2.7.0's otel plugin when the
Postgres config store already holds data from an earlier boot? And what turns it off again?

Local docker only, invented data. One postgres:18 config store persists across six Bifrost boots;
the SQLite logs_store sits on a fresh /app/data per boot, as on the anonymous alloc volume in
production. Bifrost, a canned OpenAI upstream and an OTLP/HTTP sink share one network namespace.
Each boot makes one chat call and counts the exports the sink receives, by service name.

  A  config.json without plugins (seeds the store)
  B  same store, otel entry added (service bf-phase-b)          <- the risk
  C  same store, entry removed again (default source_of_truth split)
  D  same store, entry back with enabled: false
  E  same boot as D, plugin turned on with PUT /api/plugins/otel (service bf-phase-e), no restart
  F  same store, source_of_truth "config.json" and "plugins": []
  G  same store, source_of_truth "config.json" and the otel entry (service bf-phase-g)

Disk on the docker host is nearly full, so every container keeps its writable data on tmpfs,
config.json and the helper scripts go in through environment variables, and logs are capped.

Exits 0 only when A exports nothing and a config.json route (B, or G with source_of_truth) exports spans.
"""

import json
import os
import sys
import time
import urllib.request

from common import call, check, logs, results, sh, wait_http

BIFROST = "docker.io/maximhq/bifrost:v2.7.0"
PGIMG = "postgres:18-alpine"
PY = "python:3.12-alpine"
NET, PGN, NSN, SKN, BFN = "bfp-net", "bfp-pg", "bfp-ns", "bfp-sink", "bfp-bifrost"
BF_PORT = 18393
BF = f"http://127.0.0.1:{BF_PORT}"
HERE = os.path.dirname(os.path.abspath(__file__))
LOGOPT = ["--log-opt", "max-size=300k", "--log-opt", "max-file=1"]


def src(name):
    with open(os.path.join(HERE, name)) as f:
        return f.read()


def otel(svc, enabled=True):
    return {"enabled": enabled, "name": "otel", "config": {
        "service_name": svc, "collector_url": "http://127.0.0.1:4320/v1/traces",
        "trace_type": "genai_extension", "protocol": "http", "insecure": True}}


def config(plugins=None, source_of_truth=None):
    c = {
        "$schema": "https://www.getbifrost.ai/schema",
        "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": False},
        "providers": {"openai": {
            "keys": [{"name": "fake", "value": "sk-invented-0000", "models": ["*"], "weight": 1.0}],
            "network_config": {"base_url": "http://127.0.0.1:9000", "allow_private_network": True,
                               "default_request_timeout_in_seconds": 10}}},
        "config_store": {"enabled": True, "type": "postgres", "config": {
            "host": PGN, "port": "5432", "user": "bifrost", "password": "invented-pw",
            "db_name": "bifrost", "ssl_mode": "disable"}},
        "logs_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/logs.db"}},
    }
    if plugins is not None:
        c["plugins"] = plugins
    if source_of_truth:
        c["source_of_truth"] = source_of_truth
    return c


def exports():
    return [l for l in logs(SKN).splitlines() if l.startswith("EXPORT")]


def chat_and_count(label):
    before = len(exports())
    req = urllib.request.Request(f"{BF}/v1/chat/completions", method="POST", data=json.dumps({
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": "What is a spike? (invented)"}]}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            s = r.status
    except urllib.error.HTTPError as e:
        s = e.code
    check(f"{label}: chat call 200", s == 200, s)
    time.sleep(7)
    new = exports()[before:]
    svcs = sorted({n for l in new for n in (l.split()[3].split(",") if len(l.split()) > 3 else [])})
    print(f"  {label}: {len(new)} exports after the call, service names {svcs}")
    return new, svcs


def plugin_state(label):
    s, b = call(BF, "GET", "/api/plugins/otel")
    print(f"  {label}: GET /api/plugins/otel -> {s} {b[:400]}")
    s, b = call(BF, "GET", "/api/plugins/loaded")
    print(f"  {label}: GET /api/plugins/loaded -> {s} {b[:600]}")


def boot(label, cfg):
    sh("docker", "rm", "-f", BFN, check=False)
    print(f"\n=== {label}: plugins={json.dumps(cfg.get('plugins', '<absent>'))} "
          f"source_of_truth={cfg.get('source_of_truth', '<default>')}", flush=True)
    sh("docker", "run", "-d", "--name", BFN, "--network", f"container:{NSN}", *LOGOPT,
       "--tmpfs", "/app/data:rw,mode=1777", "-e", f"BFCFG={json.dumps(cfg)}",
       "--entrypoint", "sh", BIFROST, "-c",
       'printf "%s" "$BFCFG" > /app/data/config.json && exec /app/docker-entrypoint.sh /app/main')
    wait_http(f"{BF}/health", "bifrost", BFN)
    time.sleep(1)
    lines = [l[:220] for l in logs(BFN).splitlines()
             if "otel" in l.lower() or "plugin" in l.lower() and ("warn" in l.lower() or "error" in l.lower())]
    print(f"  {label}: bifrost log lines on otel / plugin warnings: {len(lines)}", *lines[-6:], sep="\n    ")
    plugin_state(label)


def pg_plugins(label):
    out = sh("docker", "exec", PGN, "psql", "-U", "bifrost", "-d", "bifrost", "-At", "-c",
             "select name, enabled, left(config_hash, 12) from config_plugins order by name", check=False)
    print(f"  {label}: config_plugins rows: {out.strip().replace(chr(10), ' | ') or '<none or no table>'}")


def cleanup():
    sh("docker", "rm", "-f", BFN, SKN, NSN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


b_ok = False
cleanup()
sh("docker", "network", "create", NET)
try:
    sh("docker", "run", "-d", "--name", PGN, "--network", NET, "-e", "POSTGRES_USER=bifrost",
       "-e", "POSTGRES_PASSWORD=invented-pw", "-e", "POSTGRES_DB=bifrost",
       "--tmpfs", "/var/lib/postgresql:rw,mode=1777", *LOGOPT, PGIMG)
    for _ in range(60):
        if subprocess_ok := (sh("docker", "exec", PGN, "pg_isready", "-U", "bifrost", "-h", "127.0.0.1",
                                check=False).find("accepting") >= 0):
            break
        time.sleep(1)
    time.sleep(2)
    print("postgres:", sh("docker", "exec", PGN, "postgres", "--version").strip())

    sh("docker", "run", "-d", "--name", NSN, "--network", NET, "-p", f"{BF_PORT}:8080", *LOGOPT,
       "-e", f"SRC={src('fake_openai.py')}", PY, "python", "-u", "-c", "import os; exec(os.environ['SRC'])")
    sh("docker", "run", "-d", "--name", SKN, "--network", f"container:{NSN}", *LOGOPT,
       "-e", f"SRC={src('otlp_sink.py')}", PY, "python", "-u", "-c", "import os; exec(os.environ['SRC'])")
    time.sleep(2)

    boot("A", config())
    pg_plugins("A")
    new, _ = chat_and_count("A")
    check("A: no exports without a plugins entry", not new, len(new))

    boot("B", config([otel("bf-phase-b")]))
    pg_plugins("B")
    new, svcs = chat_and_count("B")
    b_ok = "bf-phase-b" in svcs
    print(f"  RESULT B (otel entry added, default source_of_truth): exporting = {b_ok} {svcs}")

    boot("C", config())
    pg_plugins("C")
    new, svcs = chat_and_count("C")
    print(f"  RESULT C (entry removed, split): plugin still exporting = {bool(new)} {svcs}")

    boot("D", config([otel("bf-phase-b", enabled=False)]))
    pg_plugins("D")
    new, svcs = chat_and_count("D")
    print(f"  RESULT D (enabled: false in file): plugin still exporting = {bool(new)} {svcs}")

    s, b = call(BF, "PUT", "/api/plugins/otel", body={"enabled": True, "config": otel("bf-phase-e")["config"]})
    print(f"\n=== E: PUT /api/plugins/otel -> {s} {b[:300]}")
    time.sleep(2)
    plugin_state("E")
    pg_plugins("E")
    new, svcs = chat_and_count("E")
    print(f"  RESULT E (admin API enable, no restart): exporting = {bool(new)} {svcs}")

    boot("F", config([], source_of_truth="config.json"))
    pg_plugins("F")
    new, svcs = chat_and_count("F")
    print(f"  RESULT F (source_of_truth config.json, plugins []): plugin still exporting = {bool(new)} {svcs}")
    errs = [l[:220] for l in logs(BFN).splitlines() if "error" in l.lower() or "fatal" in l.lower()]
    print(f"  F: bifrost error lines: {len(errs)}", *errs[-5:], sep="\n    ")

    boot("G", config([otel("bf-phase-g")], source_of_truth="config.json"))
    pg_plugins("G")
    new, svcs = chat_and_count("G")
    print(f"  RESULT G (source_of_truth config.json, otel entry): exporting = {bool(new)} {svcs}")
    check("B or G: a config.json route enables otel on an existing store", b_ok or "bf-phase-g" in svcs,
          {"B": b_ok, "G": "bf-phase-g" in svcs})
finally:
    cleanup()

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
