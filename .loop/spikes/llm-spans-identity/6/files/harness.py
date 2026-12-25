"""Shared stack for the llm-spans-identity spikes (local docker only, invented names).

OpenObserve Enterprise v1.2.0 (production digest, no S3), Alloy v1.19.2 and Bifrost 2.7.0 with a stub
upstream. Bifrost, Alloy and the stub share one network namespace, so Bifrost exports to Alloy on
127.0.0.1:4319 as on radxa with network_mode=host. Alloy fans the batch out to a debug exporter (the
stand-in for Tempo, raw spans) and to the planned otelcol.processor.transform, which feeds OpenObserve.
Bifrost's otel entry is the production one plus apply_trace_dimensions_to_child_spans. Providers are
named as in production: ollama (chat) and embark (openai-based custom provider, embeddings), both
pointed at the stub.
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

O2_IMG = "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
BIFROST = "docker.io/maximhq/bifrost:v2.7.0"
ALLOY = "grafana/alloy:v1.19.2"
PY = "python:3.12-alpine"
ROOT = ("root@example.com", "Complexpass#123")
NET, O2N, ALN, UPN, BFN = "lspan-net", "lspan-o2", "lspan-alloy", "lspan-up", "lspan-bf"
O2_PORT, BF_PORT = 15491, 18491
O2 = f"http://127.0.0.1:{O2_PORT}"
BF = f"http://127.0.0.1:{BF_PORT}"
HERE = os.path.dirname(os.path.abspath(__file__))
BF_ADMIN = ("admin", "invented-pass-1")
results = []
tmpdirs = []

# The planned transform, verbatim as it would go into alloy.hcl (inside a raw string there too).
TRANSFORM = r'''
otelcol.processor.transform "openobserve" {
  error_mode = "ignore"

  trace_statements {
    context = "span"
    statements = [
      `set(attributes["gen_ai.conversation.id"], attributes["session.id"]) where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and attributes["session.id"] != nil and attributes["gen_ai.conversation.id"] == nil`,
      `delete_matching_keys(attributes, "^(gen_ai\\.(operation|provider|request|response|usage|input|output|system|agent|prompt|completion|tool)|llm\\.|input|output)") where resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER`,
    ]
  }

  output {
    traces = [otelcol.exporter.otlphttp.openobserve.input]
  }
}
'''

ALLOY_CFG = r'''
otelcol.receiver.otlp "default" {
  grpc { endpoint = "127.0.0.1:4319" }
  output { traces = [otelcol.processor.batch.default.input] }
}
otelcol.processor.batch "default" {
  timeout = "1s"
  output { traces = [otelcol.exporter.debug.tempo_standin.input, otelcol.exporter.otlphttp.raw.input, otelcol.processor.transform.openobserve.input] }
}
// Control leg: the same batch, untransformed, into stream "raw", to compare before and after.
otelcol.exporter.otlphttp "raw" {
  client {
    endpoint = "http://lspan-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
    headers  = { "stream-name" = "raw" }
  }
}
otelcol.exporter.debug "tempo_standin" {
  verbosity = "detailed"
}
otelcol.auth.basic "openobserve" {
  username = "alloy"
  password = "__TOKEN__"
}
otelcol.exporter.otlphttp "openobserve" {
  client {
    endpoint = "http://lspan-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
  }
}
'''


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
        with urllib.request.urlopen(req, data=data, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:900]}", flush=True)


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
    sh("docker", "rm", "-f", "-v", BFN, UPN, ALN, O2N, check=False)
    sh("docker", "network", "rm", NET, check=False)
    for d in tmpdirs:
        shutil.rmtree(d, ignore_errors=True)


# Variant: a call Bifrost refuses before any provider call (bifrost.error.type policy_*: model blocked,
# unknown key, budget) has no CLIENT span, so its root stays its one LLM span.
TRANSFORM_KEEP_POLICY_REFUSALS = TRANSFORM.replace(
    'resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER`,\n    ]',
    'resource.attributes["service.name"] == "bifrost" and kind == SPAN_KIND_SERVER and not IsMatch(attributes["bifrost.error.type"], "^policy_")`,\n    ]')
assert TRANSFORM_KEEP_POLICY_REFUSALS != TRANSFORM


def start_stack(transform=TRANSFORM):
    print("transform:", transform, flush=True)
    alloy_cfg = ALLOY_CFG + transform
    cleanup()
    sh("docker", "network", "create", NET)
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{O2_PORT}:5080"]
    for k, v in {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1],
                 "ZO_DATA_DIR": "/data/", "ZO_TELEMETRY": "false"}.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_IMG)
    wait_http(f"{O2}/healthz", "openobserve", O2N)
    time.sleep(4)
    s, b = call(O2, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    if s != 200:
        sys.exit(f"ingestion token: {s} {b}")
    token = json.loads(b)["data"]["token"]
    tmpdirs.append(tempfile.mkdtemp(prefix="lspan-alloy-"))
    cfg = os.path.join(tmpdirs[-1], "config.alloy")
    with open(cfg, "w") as f:
        f.write(alloy_cfg.replace("__TOKEN__", token))
    sh("docker", "create", "--name", ALN, "--network", NET, "-p", f"{BF_PORT}:8080", ALLOY, "run",
       "/etc/alloy/config.alloy", "--server.http.listen-addr=127.0.0.1:12345", "--storage.path=/tmp/alloy",
       "--stability.level=experimental")  # only for the debug exporter, the Tempo stand-in
    sh("docker", "cp", cfg, f"{ALN}:/etc/alloy/config.alloy")
    sh("docker", "start", ALN)
    sh("docker", "create", "--name", UPN, "--network", f"container:{ALN}", PY, "python", "-u", "/stub.py")
    sh("docker", "cp", os.path.join(HERE, "stub_upstream.py"), f"{UPN}:/stub.py")
    sh("docker", "start", UPN)
    time.sleep(3)
    if "Error" in logs(ALN)[:3000] and "error_mode" not in logs(ALN)[:3000]:
        print(logs(ALN)[-3000:])
    start_bifrost()


def otel_plugin():
    return {"enabled": True, "name": "otel", "config": {
        "service_name": "bifrost", "collector_url": "127.0.0.1:4319", "trace_type": "genai_extension",
        "protocol": "grpc", "insecure": True, "plugin_span_filter": {"mode": "include", "plugins": []},
        "disable_root_span_content": True, "apply_trace_dimensions_to_child_spans": True}}


def start_bifrost():
    data = tempfile.mkdtemp(prefix="lspan-bf-")
    tmpdirs.append(data)
    os.chmod(data, 0o777)
    plugin = otel_plugin()
    print("otel plugin entry:", json.dumps(plugin), flush=True)
    stub = "http://127.0.0.1:9000"
    conf = {
        "$schema": "https://www.getbifrost.ai/schema",
        "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": True},
        "providers": {
            "ollama": {
                "keys": [{"name": "ollama-stub", "value": "invented-key-0", "models": ["*"], "weight": 1.0,
                          "ollama_key_config": {"url": stub}}],
                "network_config": {"base_url": stub, "allow_private_network": True,
                                   "default_request_timeout_in_seconds": 10, "max_retries": 0}},
            "embark": {
                "keys": [{"name": "embark-stub", "value": "invented-key-1", "models": ["*"], "weight": 1.0}],
                "network_config": {"base_url": stub, "allow_private_network": True,
                                   "default_request_timeout_in_seconds": 10, "max_retries": 0},
                "custom_provider_config": {"base_provider_type": "openai", "allowed_requests": {
                    "embedding": True, "rerank": True, "chat_completion": False, "chat_completion_stream": False,
                    "text_completion": False, "speech": False, "transcription": False}}},
        },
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


def create_vk(name, models=("*",)):
    s, b = call(BF, "POST", "/api/governance/virtual-keys", BF_ADMIN, body={
        "name": name, "is_active": True,
        "provider_configs": [
            {"provider": "ollama", "allowed_models": list(models), "key_ids": ["*"], "weight": 1},
            {"provider": "embark", "allowed_models": ["*"], "key_ids": ["*"], "weight": 1}]})
    j = json.loads(b) if s and s < 300 else {}
    vk = (j.get("virtual_key") or j.get("data") or j).get("value")
    print(f"create virtual key {name}:", s, "ok" if vk else b[:300], flush=True)
    if not vk:
        print(logs(BFN)[-3000:])
        sys.exit("no virtual key value")
    return vk


def chat(vk, model, headers=None, expect=200):
    h = {"Content-Type": "application/json", "x-bf-vk": vk}
    h.update(headers or {})
    s, b = call(BF, "POST", "/v1/chat/completions", headers=h, body={
        "model": model, "messages": [{"role": "user", "content": "What is a spike? (invented)"}]})
    print(f"chat {model} headers={sorted((headers or {}).keys())}: {s} {b[:200]}", flush=True)
    return s


def embed(vk, model="embark/embedding", headers=None):
    h = {"Content-Type": "application/json", "x-bf-vk": vk}
    h.update(headers or {})
    s, b = call(BF, "POST", "/v1/embeddings", headers=h,
                body={"model": model, "input": ["an invented sentence"]})
    print(f"embed {model}: {s} {b[:200]}", flush=True)
    return s


def put_agent_mapping():
    body = {"agent_name_fields": ["bifrost.virtual_key.name"], "agent_id_fields": [], "env_fields": [],
            "version_fields": []}
    s, b = call(O2, "PUT", "/api/default/settings/gen_ai/agent_mapping", ROOT, body)
    print("PUT agent mapping:", s, b[:200], flush=True)


def now_us():
    return time.time_ns() // 1000


def window(minutes=30):
    n = now_us()
    return {"start_time": n - minutes * 60_000_000, "end_time": n + 60_000_000}


def search(sql, minutes=30):
    w = window(minutes)
    s, b = call(O2, "POST", "/api/default/_search?type=traces", ROOT, {"query": {
        "sql": sql, **w, "from": 0, "size": 1000}})
    if s != 200:
        print("search failed:", s, b[:300])
    return json.loads(b).get("hits", []) if s == 200 else []


def spans(stream="default"):
    return search(f'SELECT * FROM "{stream}"')


def get(path, params):
    return call(O2, "GET", f"{path}?{urllib.parse.urlencode(params)}", ROOT)


def sessions(filter_sql=None):
    p = {"from": 0, "size": 25, **window(), "sort_by": "end_time", "sort_order": "desc"}
    if filter_sql:
        p["filter"] = filter_sql
    s, b = get("/api/default/default/traces/session", p)
    print(f"sessions filter={filter_sql!r}: {s} {b[:700]}", flush=True)
    return json.loads(b) if s == 200 else {}


def show(trace_spans, keys=("gen_ai", "session", "bifrost_virtual_key_name", "traceloop", "cost", "llm_")):
    for h in sorted(trace_spans, key=lambda h: h.get("start_time", 0)):
        cols = {k: str(v)[:40] for k, v in sorted(h.items()) if any(x in k for x in keys)
                and not k.startswith("gen_ai_usage_prompt_token_details") and not k.startswith("gen_ai_usage_completion_token_details")}
        print(f"  span '{h.get('operation_name')}' kind={h.get('span_kind')} status={h.get('span_status')} {cols}", flush=True)


def by_trace(all_spans):
    out = {}
    for h in all_spans:
        out.setdefault(h["trace_id"], []).append(h)
    return out


def llm_spans(trace_spans):
    """Spans the health panel counts as LLM spans (LLM_SPAN_COLUMN = gen_ai_operation_name)."""
    return [h for h in trace_spans if h.get("gen_ai_operation_name")]


def wait_ingest(secs=20):
    time.sleep(secs)


LABEL = "x-bf-dim-spike.call"


def by_label(all_spans):
    """Spans grouped by the spike.call dimension, which Bifrost merges onto every span of a call."""
    out = {}
    for h in all_spans:
        out.setdefault(h.get("spike_call"), []).append(h)
    return out


# Added for the streaming and wrapper spikes (round-1 plan review p1, p2).
def chat_stream(vk, model, headers=None, include_usage=False):
    h = {"Content-Type": "application/json", "x-bf-vk": vk}
    h.update(headers or {})
    body = {"model": model, "stream": True,
            "messages": [{"role": "user", "content": "What is a spike? (invented)"}]}
    if include_usage:
        body["stream_options"] = {"include_usage": True}
    s, b = call(BF, "POST", "/v1/chat/completions", headers=h, body=body)
    print(f"chat stream {model} usage={include_usage} headers={sorted((headers or {}).keys())}: {s} "
          f"{b.count('data:')} data lines, tail {b[-300:]!r}", flush=True)
    return s


def messages(vk, model, headers=None, stream=False):
    h = {"Content-Type": "application/json", "x-bf-vk": vk, "anthropic-version": "2023-06-01"}
    h.update(headers or {})
    body = {"model": model, "max_tokens": 64, "stream": stream,
            "messages": [{"role": "user", "content": "What is a spike? (invented)"}]}
    s, b = call(BF, "POST", "/anthropic/v1/messages", headers=h, body=body)
    print(f"anthropic messages {model} stream={stream} headers={sorted((headers or {}).keys())}: {s} "
          f"len={len(b)} tail {b[-300:]!r}", flush=True)
    return s


SESSION_DIM = "x-bf-dim-traceloop.association.properties.session_id"
