"""Does Bifrost 2.7.0's otel plugin put gen_ai spans into OpenObserve Enterprise v1.2.0's LLM view,
through Alloy's loopback OTLP receiver (gRPC 127.0.0.1:4319 and HTTP 127.0.0.1:4320, no TLS)?

Local docker only, invented data. Bifrost, Alloy and a canned OpenAI upstream share one network
namespace, so Bifrost exports to 127.0.0.1 as it would on radxa with network_mode=host. Alloy
forwards to OpenObserve over OTLP/HTTP with an org ingestion token, as alloy.hcl does.
Bifrost runs twice: once with protocol grpc, once with protocol http. Each run makes one chat call.
Exits 0 only when, for both runs, spans land with gen_ai_operation_name and gen_ai_response_model
set and the LLM Insights token-trend query (copied from the v1.2.0 UI bundle) returns the model.
"""

import json
import os
import sys
import tempfile
import time
import urllib.request

from common import (O2_ENT, ROOT, call, check, logs, results, sh, start_pg_fga, wait_http)

BIFROST = "docker.io/maximhq/bifrost:v2.7.0"
ALLOY = "grafana/alloy:v1.19.2"
PY = "python:3.12-alpine"
NET, PGN, FGAN, O2N = "bfs-net", "bfs-pg", "bfs-fga", "bfs-o2"
ALN, UPN, BFN = "bfs-alloy", "bfs-upstream", "bfs-bifrost"
O2_PORT, FGA_PORT, BF_PORT = 15391, 18391, 18392
O2 = f"http://127.0.0.1:{O2_PORT}"
BF = f"http://127.0.0.1:{BF_PORT}"
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "gpt-4o-mini"

ALLOY_CFG = """
otelcol.receiver.otlp "default" {
  grpc { endpoint = "127.0.0.1:4319" }
  http { endpoint = "127.0.0.1:4320" }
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
    endpoint = "http://bfs-o2:5080/api/default"
    auth     = otelcol.auth.basic.openobserve.handler
  }
}
"""

# token-trend panel, llmInsightsDashboard.utils chunk of the v1.2.0 UI
TOKEN_TREND = """SELECT histogram(_timestamp, '1 minute') as ts, gen_ai_response_model as model,
 COALESCE(SUM(CASE WHEN (gen_ai_operation_name IS NULL OR gen_ai_operation_name IN
 ('chat', 'text_completion', 'generate_content', 'embeddings')) THEN gen_ai_usage_total_tokens ELSE 0 END), 0) as tokens
 FROM "default" WHERE gen_ai_operation_name IS NOT NULL AND gen_ai_response_model IS NOT NULL
 AND service_name = '%s' GROUP BY ts, gen_ai_response_model ORDER BY ts"""


def otel_plugin(protocol, url, svc):
    return {"enabled": True, "name": "otel", "config": {
        "service_name": svc, "collector_url": url, "trace_type": "genai_extension",
        "protocol": protocol, "insecure": True}}


def bifrost_config(plugin):
    return {
        "$schema": "https://www.getbifrost.ai/schema",
        "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": False},
        "providers": {"openai": {
            "keys": [{"name": "fake", "value": "sk-invented-0000", "models": ["*"], "weight": 1.0}],
            "network_config": {"base_url": "http://127.0.0.1:9000", "allow_private_network": True,
                               "default_request_timeout_in_seconds": 10}}},
        "plugins": [plugin],
    }


def run_bifrost(protocol, url, svc):
    sh("docker", "rm", "-f", BFN, check=False)
    data = tempfile.mkdtemp(prefix="bfs-data-")
    os.chmod(data, 0o777)
    plugin = otel_plugin(protocol, url, svc)
    print(f"\n=== bifrost run {protocol}: plugin entry\n{json.dumps(plugin, indent=2)}", flush=True)
    with open(os.path.join(data, "config.json"), "w") as f:
        json.dump(bifrost_config(plugin), f)
    sh("docker", "run", "-d", "--name", BFN, "--network", f"container:{ALN}",
       "-v", f"{data}:/app/data", BIFROST)
    wait_http(f"{BF}/health", "bifrost", BFN)
    req = urllib.request.Request(f"{BF}/v1/chat/completions", method="POST", data=json.dumps({
        "model": f"openai/{MODEL}",
        "messages": [{"role": "user", "content": "What is a spike? (invented)"}]}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            s, b = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        s, b = e.code, e.read().decode()
    check(f"{protocol}: chat call through bifrost 200", s == 200, f"{s} {b[:200]}")
    time.sleep(6)
    lines = [l for l in logs(BFN).splitlines() if "otel" in l.lower() or "export" in l.lower()]
    print(f"bifrost {protocol} log lines mentioning otel/export: {len(lines)}", *lines[-8:], sep="\n    ")
    sh("docker", "rm", "-f", BFN, check=False)


def search(sql, minutes=30):
    now = time.time_ns() // 1000
    return call(O2, "POST", "/api/default/_search?type=traces", ROOT, {"query": {
        "sql": sql, "start_time": now - minutes * 60_000_000, "end_time": now + 60_000_000,
        "from": 0, "size": 100}})


def cleanup():
    sh("docker", "rm", "-f", BFN, UPN, ALN, O2N, FGAN, PGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


cleanup()
sh("docker", "network", "create", NET)
try:
    start_pg_fga(NET, PGN, FGAN, FGA_PORT)
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data",
           "ZO_TELEMETRY": "false", "O2_OPENFGA_ENABLED": "true",
           "O2_OPENFGA_BASE_URL": f"http://{FGAN}:8080"}
    args = ["docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{O2_PORT}:5080"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    sh(*args, O2_ENT)
    wait_http(f"{O2}/healthz", "openobserve", O2N)
    time.sleep(4)
    s, b = call(O2, "GET", "/config")
    print("openobserve build_type:", json.loads(b).get("build_type") if s == 200 else s)

    s, b = call(O2, "POST", "/api/default/ingestion-tokens", ROOT, {"name": "alloy"})
    check("mint org ingestion token", s == 200, f"{s} {b[:80]}")
    token = json.loads(b)["data"]["token"]
    print("token prefix:", token[:5])

    cfg = os.path.join(HERE, "config.alloy")
    with open(cfg, "w") as f:
        f.write(ALLOY_CFG % token)
    sh("docker", "create", "--name", ALN, "--network", NET, "-p", f"{BF_PORT}:8080", ALLOY, "run",
       "/etc/alloy/config.alloy", "--server.http.listen-addr=127.0.0.1:12345", "--storage.path=/tmp/alloy")
    sh("docker", "cp", cfg, f"{ALN}:/etc/alloy/config.alloy")
    os.remove(cfg)
    sh("docker", "start", ALN)
    time.sleep(3)

    sh("docker", "create", "--name", UPN, "--network", f"container:{ALN}", PY, "python", "-u", "/fake_openai.py")
    sh("docker", "cp", os.path.join(HERE, "fake_openai.py"), f"{UPN}:/fake_openai.py")
    sh("docker", "start", UPN)
    time.sleep(2)

    run_bifrost("grpc", "127.0.0.1:4319", "bifrost-grpc")
    run_bifrost("http", "http://127.0.0.1:4320/v1/traces", "bifrost-http")
    print("\nupstream log:", logs(UPN).strip().replace("\n", " | "))
    alloy_err = [l for l in logs(ALN).splitlines() if "level=error" in l or "level=warn" in l]
    print(f"alloy warn/error lines: {len(alloy_err)}", *alloy_err[-5:], sep="\n    ")

    time.sleep(15)
    for svc in ("bifrost-grpc", "bifrost-http"):
        print(f"\n=== {svc}")
        s, b = search(f"SELECT * FROM \"default\" WHERE service_name = '{svc}'")
        hits = json.loads(b).get("hits", []) if s == 200 else []
        check(f"{svc}: spans in traces stream 'default'", hits, f"{s} spans={len(hits)} {b[:150] if s != 200 else ''}")
        for h in hits:
            gen = {k: (str(v)[:60]) for k, v in sorted(h.items()) if k.startswith("gen_ai")}
            print(f"  span '{h.get('operation_name')}' kind={h.get('span_kind')} gen_ai: {json.dumps(gen)}")
        other = sorted({k for h in hits for k in h if not k.startswith("gen_ai")})
        print("  other columns:", other)
        llm = [h for h in hits if h.get("gen_ai_operation_name") and h.get("gen_ai_response_model")]
        check(f"{svc}: a span has gen_ai_operation_name and gen_ai_response_model", llm,
              [(h.get("gen_ai_operation_name"), h.get("gen_ai_response_model"),
                h.get("gen_ai_usage_input_tokens"), h.get("gen_ai_usage_output_tokens"),
                h.get("gen_ai_usage_total_tokens"), h.get("gen_ai_provider_name") or h.get("gen_ai_system"))
               for h in llm])
        s, b = search(TOKEN_TREND % svc)
        rows = json.loads(b).get("hits", []) if s == 200 else []
        check(f"{svc}: LLM Insights token-trend query returns the model", any(MODEL in str(r.get("model")) for r in rows),
              f"{s} {rows if s == 200 else b[:200]}")

    now = time.time_ns() // 1000
    s, b = call(O2, "GET", f"/api/default/gen_ai/data_health?stream_name=default&start_time={now - 1_800_000_000}&end_time={now}", ROOT)
    check("gen_ai/data_health 200", s == 200, f"{s} {b[:600]}")
    s, b = call(O2, "GET", f"/api/default/default/traces/session?from=0&size=10&start_time={now - 1_800_000_000}"
                f"&end_time={now}&sort_by=end_time&sort_order=desc", ROOT)
    print("sessions API:", s, b[:300])
finally:
    cleanup()

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
