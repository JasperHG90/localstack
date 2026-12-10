"""Shared stack for the llm-traces-sessions-agents spikes (local docker only, invented data).

OpenObserve Enterprise v1.2.0, Alloy v1.19.2 and Bifrost 2.7.0 with a canned OpenAI upstream.
Bifrost, Alloy and the upstream share one network namespace, so Bifrost exports to Alloy on
127.0.0.1:4319 (gRPC) as on radxa with network_mode=host; Alloy forwards to OpenObserve over
OTLP/HTTP with an org ingestion token, as alloy.hcl does. The otel plugin entry matches
deployments/applications/services/bifrost.hcl. Bifrost enforces auth on inference and calls go
through one virtual key, created over the governance API on a SQLite config store.
"""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

O2_IMG = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
BIFROST = "docker.io/maximhq/bifrost:v2.7.0"
ALLOY = "grafana/alloy:v1.19.2"
PY = "python:3.12-alpine"
ROOT = ("root@example.com", "Complexpass#123")
NET, O2N, ALN, UPN, BFN = "llms-net", "llms-o2", "llms-alloy", "llms-up", "llms-bf"
O2_PORT, BF_PORT = 15471, 18471
O2 = f"http://127.0.0.1:{O2_PORT}"
BF = f"http://127.0.0.1:{BF_PORT}"
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "gpt-4o-mini"
VK_NAME = "agent-alpha"
BF_ADMIN = ("admin", "invented-pass-1")
results = []
tmpdirs = []

ALLOY_CFG = """
otelcol.receiver.otlp "default" {
  grpc { endpoint = "127.0.0.1:4319" }
  output { traces = [otelcol.processor.batch.default.input] }
}
otelcol.processor.batch "default" {
  timeout = "1s"
  output { traces = [otelcol.exporter.otlphttp.openobserve.input] }
}
otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = "%s"
}
otelcol.exporter.otlphttp "openobserve" {
  client {
    endpoint = "http://llms-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
  }
}
"""


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"command failed: {' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def call(base, method, path, who=None, body=None, headers=None):
    req = urllib.request.Request(base + path, method=method)
    if who:
        req.add_header("Authorization", "Basic " + base64.b64encode(f"{who[0]}:{who[1]}".encode()).decode())
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:600]}", flush=True)


def logs(c):
    r = subprocess.run(["docker", "logs", c], capture_output=True, text=True)
    return r.stdout + r.stderr


def wait_http(url, what, container, tries=90):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(1)
    print(logs(container)[-4000:])
    sys.exit(f"{what} did not start")


def cleanup():
    sh("docker", "rm", "-f", BFN, UPN, ALN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)
    for d in tmpdirs:
        shutil.rmtree(d, ignore_errors=True)


def start_o2_alloy_upstream():
    cleanup()
    sh("docker", "network", "create", NET)
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{O2_PORT}:5080"]
    for k, v in {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
                 "ZO_DATA_DIR": "/data", "ZO_TELEMETRY": "false"}.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_IMG)
    wait_http(f"{O2}/healthz", "openobserve", O2N)
    time.sleep(4)
    s, b = call(O2, "GET", "/config")
    print("openobserve build_type:", json.loads(b).get("build_type") if s == 200 else s, flush=True)
    s, b = call(O2, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    if s != 200:
        sys.exit(f"ingestion token: {s} {b}")
    token = json.loads(b)["data"]["token"]
    tmpdirs.append(tempfile.mkdtemp(prefix="llms-alloy-"))
    cfg = os.path.join(tmpdirs[-1], "config.alloy")
    with open(cfg, "w") as f:
        f.write(ALLOY_CFG % token)
    sh("docker", "create", "--name", ALN, "--network", NET, "-p", f"{BF_PORT}:8080", ALLOY, "run",
       "/etc/alloy/config.alloy", "--server.http.listen-addr=127.0.0.1:12345", "--storage.path=/tmp/alloy")
    sh("docker", "cp", cfg, f"{ALN}:/etc/alloy/config.alloy")
    sh("docker", "start", ALN)
    sh("docker", "create", "--name", UPN, "--network", f"container:{ALN}", PY, "python", "-u", "/fake_openai.py")
    sh("docker", "cp", os.path.join(HERE, "fake_openai.py"), f"{UPN}:/fake_openai.py")
    sh("docker", "start", UPN)
    time.sleep(3)


def otel_plugin(extra=None):
    cfg = {"service_name": "bifrost", "collector_url": "127.0.0.1:4319", "trace_type": "genai_extension",
           "protocol": "grpc", "insecure": True, "plugin_span_filter": {"mode": "include", "plugins": []},
           "disable_root_span_content": True}
    cfg.update(extra or {})
    return {"enabled": True, "name": "otel", "config": cfg}


def start_bifrost(extra=None):
    """Start Bifrost with the prod otel entry (plus extra keys) and return a fresh virtual key value."""
    sh("docker", "rm", "-f", BFN, check=False)
    data = tempfile.mkdtemp(prefix="llms-bf-")
    tmpdirs.append(data)
    os.chmod(data, 0o777)
    plugin = otel_plugin(extra)
    print("otel plugin entry:", json.dumps(plugin), flush=True)
    conf = {
        "$schema": "https://www.getbifrost.ai/schema",
        "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": True},
        "providers": {"openai": {
            "keys": [{"name": "fake", "value": "sk-invented-0000", "models": ["*"], "weight": 1.0}],
            "network_config": {"base_url": "http://127.0.0.1:9000", "allow_private_network": True,
                               "default_request_timeout_in_seconds": 10}}},
        "governance": {"auth_config": {"is_enabled": True, "admin_username": BF_ADMIN[0],
                                       "admin_password": BF_ADMIN[1]}},
        "config_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/config.db"}},
        "plugins": [plugin],
    }
    with open(os.path.join(data, "config.json"), "w") as f:
        json.dump(conf, f)
    sh("docker", "run", "-d", "--name", BFN, "--network", f"container:{ALN}", "-v", f"{data}:/app/data", BIFROST)
    wait_http(f"{BF}/health", "bifrost", BFN)
    time.sleep(2)
    return create_vk(VK_NAME)


def create_vk(name):
    s, b = call(BF, "POST", "/api/governance/virtual-keys", BF_ADMIN, body={
        "name": name, "is_active": True,
        "provider_configs": [{"provider": "openai", "allowed_models": ["*"], "key_ids": ["*"], "weight": 1}]})
    print(f"create virtual key {name}:", s, b[:120], flush=True)
    j = json.loads(b) if s and s < 300 else {}
    vk = (j.get("virtual_key") or j.get("data") or j).get("value")
    if not vk:
        print(logs(BFN)[-3000:])
        sys.exit("no virtual key value")
    return vk


def chat(vk, headers=None, text="What is a spike? (invented)"):
    h = {"Content-Type": "application/json", "x-bf-vk": vk}
    h.update(headers or {})
    s, b = call(BF, "POST", "/v1/chat/completions", headers=h, body={
        "model": f"openai/{MODEL}", "messages": [{"role": "user", "content": text}]})
    check(f"chat call 200 with {sorted((headers or {}).keys())}", s == 200, f"{s} {b[:160]}")
    return s


def now_us():
    return time.time_ns() // 1000


def search(sql, minutes=30):
    n = now_us()
    s, b = call(O2, "POST", "/api/default/_search?type=traces", ROOT, {"query": {
        "sql": sql, "start_time": n - minutes * 60_000_000, "end_time": n + 60_000_000, "from": 0, "size": 500}})
    return json.loads(b).get("hits", []) if s == 200 else []


def spans(minutes=30):
    return search('SELECT * FROM "default"', minutes)


def where_value(hits, value):
    """(operation_name, column) for every span column whose value equals `value`."""
    return sorted({(h.get("operation_name"), k) for h in hits for k, v in h.items() if str(v) == value})


def get(path, params):
    return call(O2, "GET", f"{path}?{urllib.parse.urlencode(params)}", ROOT)


def window(minutes=30):
    n = now_us()
    return {"start_time": n - minutes * 60_000_000, "end_time": n + 60_000_000}
