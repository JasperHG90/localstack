"""Does OpenObserve v1.2.0 (open-source build) show gen_ai OTLP spans in an LLM view?

Boots the image, ingests three gen_ai spans over OTLP/HTTP JSON, then checks:
  1. /config reports build_type=opensource
  2. the served UI bundle has the ai/llm-insights and ai/sessions routes with
     featureKey:null (no enterprise gate), and lists which AI routes ARE gated
  3. GET /api/default/gen_ai/data_health and /api/default/<stream>/traces/session
     answer 200 and return the ingested session
Records idle RSS and RSS after ingest. Exits 0 only when 1-3 hold.
"""

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

IMAGE = "openobserve/openobserve:v1.2.0"
NAME = "oo-spike-llmview"
PORT = 15081
BASE = f"http://localhost:{PORT}"
EMAIL = "root@example.com"
PASSWORD = "Spike#Pass123"
AUTH = "Basic " + base64.b64encode(f"{EMAIL}:{PASSWORD}".encode()).decode()
STREAM = "default"
SESSION = "spike-session-0001"


def http(method, path, body=None, auth=True):
    req = urllib.request.Request(BASE + path, method=method)
    if auth:
        req.add_header("Authorization", AUTH)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def rss():
    out = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", NAME],
        capture_output=True, text=True,
    ).stdout.strip()
    return out


def span(trace_id, span_id, parent, name, attrs, events, start_ns, dur_ns):
    def kv(k, v):
        if isinstance(v, int):
            return {"key": k, "value": {"intValue": str(v)}}
        return {"key": k, "value": {"stringValue": v}}
    s = {
        "traceId": trace_id, "spanId": span_id, "name": name, "kind": 3,
        "startTimeUnixNano": str(start_ns),
        "endTimeUnixNano": str(start_ns + dur_ns),
        "attributes": [kv(k, v) for k, v in attrs.items()],
        "events": [
            {"timeUnixNano": str(start_ns), "name": en,
             "attributes": [kv(k, v) for k, v in ea.items()]}
            for en, ea in events
        ],
        "status": {"code": 1},
    }
    if parent:
        s["parentSpanId"] = parent
    return s


def payload():
    now = time.time_ns()
    spans = []
    for i in range(3):
        tid = f"{i + 1:032x}"
        attrs = {
            "gen_ai.operation.name": "chat",
            "gen_ai.system": "openai",
            "gen_ai.provider.name": "openai",
            "gen_ai.request.model": "gpt-4o-mini",
            "gen_ai.response.model": "gpt-4o-mini",
            "gen_ai.usage.input_tokens": 12 + i,
            "gen_ai.usage.output_tokens": 30 + i,
            "gen_ai.conversation.id": SESSION,
            "gen_ai.prompt": "What is a spike?",
            "gen_ai.completion": "A short experiment.",
        }
        events = [
            ("gen_ai.user.message", {"content": "What is a spike?"}),
            ("gen_ai.choice", {"message": "A short experiment."}),
        ]
        spans.append(span(tid, f"{i + 1:016x}", None, "chat gpt-4o-mini",
                          attrs, events, now - (3 - i) * 1_000_000_000,
                          250_000_000))
    return {"resourceSpans": [{
        "resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": "spike-agent"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": spans}],
    }]}


def main():
    results = {}
    data_dir = tempfile.mkdtemp(prefix="oo-data-")
    subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
    subprocess.run([
        "docker", "run", "-d", "--name", NAME, "-p", f"{PORT}:5080",
        "-e", f"ZO_ROOT_USER_EMAIL={EMAIL}",
        "-e", f"ZO_ROOT_USER_PASSWORD={PASSWORD}",
        "-e", "ZO_DATA_DIR=/data", "-v", f"{data_dir}:/data", IMAGE,
    ], check=True, capture_output=True)
    try:
        for _ in range(60):
            try:
                if http("GET", "/healthz", auth=False)[0] == 200:
                    break
            except Exception:
                pass
            time.sleep(1)
        time.sleep(10)
        results["rss_idle"] = rss()

        st, body = http("GET", "/config", auth=False)
        cfg = json.loads(body)
        results["build_type"] = cfg.get("build_type")

        html = http("GET", "/web/", auth=False)[1].decode()
        idx = re.search(r"assets/index-[^\"]+\.js", html).group(0)
        js = http("GET", "/web/" + idx, auth=False)[1].decode("utf-8", "replace")
        routes = re.findall(
            r'\{key:"(\w+)",featureKey:(null|"\w+"),routeName:"(\w+)",path:"([^"]+)"',
            js)
        results["ai_routes"] = {p: fk for _, fk, _, p in routes}
        open_routes = sorted(p for _, fk, _, p in routes if fk == "null")
        results["ai_routes_open"] = open_routes
        results["ai_routes_gated"] = sorted(p for _, fk, _, p in routes if fk != "null")

        st, body = http("POST", f"/api/{STREAM}/v1/traces", payload())
        results["ingest"] = [st, body.decode()[:300]]
        time.sleep(20)  # let the ingester flush to parquet
        results["rss_after_ingest"] = rss()

        now_us = time.time_ns() // 1000
        start_us = now_us - 3600 * 1_000_000
        st, body = http("POST", f"/api/{STREAM}/_search?type=traces", {
            "query": {"sql": f'SELECT * FROM "{STREAM}"',
                      "start_time": start_us, "end_time": now_us,
                      "from": 0, "size": 10}})
        hits = json.loads(body).get("hits", []) if st == 200 else []
        results["search"] = [st, len(hits)]
        if hits:
            results["gen_ai_columns"] = sorted(k for k in hits[0] if "gen_ai" in k)

        st, body = http(
            "GET",
            f"/api/{STREAM}/gen_ai/data_health?stream_name={STREAM}"
            f"&start_time={start_us}&end_time={now_us}")
        results["data_health"] = [st, body.decode()[:800]]

        st, body = http(
            "GET",
            f"/api/{STREAM}/{STREAM}/traces/session?from=0&size=10"
            f"&start_time={start_us}&end_time={now_us}"
            f"&sort_by=end_time&sort_order=desc")
        results["sessions"] = [st, body.decode()[:800]]
        results["rss_after_queries"] = rss()
    finally:
        logs = subprocess.run(["docker", "logs", "--tail", "15", NAME],
                              capture_output=True, text=True)
        results["log_tail"] = (logs.stdout + logs.stderr)[-1500:]
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
        subprocess.run(["docker", "run", "--rm", "-v", f"{data_dir}:/d",
                        "alpine", "sh", "-c", "rm -rf /d/*"],
                       capture_output=True)
        os.rmdir(data_dir) if not os.listdir(data_dir) else None

    print(json.dumps(results, indent=2))
    ok = (
        results.get("build_type") == "opensource"
        and "llm-insights" in results.get("ai_routes_open", [])
        and "sessions" in results.get("ai_routes_open", [])
        and results.get("ingest", [0])[0] == 200
        and results.get("data_health", [0])[0] == 200
        and results.get("sessions", [0])[0] == 200
        and SESSION in results.get("sessions", [0, ""])[1]
    )
    print("RESULT:", "LLM view open in OSS build" if ok else "LLM view missing or gated")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
