"""Is a price in OpenObserve v1.2.0 per token? Throwaway container, invented spans only."""
import base64, json, subprocess, sys, time, urllib.error, urllib.request
NAME, PORT, IMG = "price-o2", 15497, "public.ecr.aws/zinclabs/openobserve-enterprise@sha256:fd5a9d28b7533697d2cc1c99f3c72713064e7776c5cb716c62bb79ab3a02ffcc"
AUTH = "Basic " + base64.b64encode(b"root@example.com:Complexpass#123").decode()
PATTERN = r"^(?:[^/]+/)?jev\-(?:latest|preview|\d+(?:\.\d+)*)$"
def call(method, path, body=None):
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode() if body is not None else None,
                                     {"authorization": AUTH, "content-type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except OSError as e: return 0, repr(e)
def attribute(key, value): return {"key": key, "value": {"intValue": str(value)} if isinstance(value, int) else {"stringValue": value}}
def span(n, model, tokens_in, tokens_out):
    now = time.time_ns()
    return {"traceId": f"{n:032x}", "spanId": f"{n:016x}", "name": "chat", "kind": 3, "startTimeUnixNano": str(now - 10**9), "endTimeUnixNano": str(now),
            "attributes": [attribute("gen_ai.operation.name", "chat"), attribute("gen_ai.request.model", "jev-latest"), attribute("gen_ai.response.model", model),
                           attribute("gen_ai.usage.input_tokens", tokens_in), attribute("gen_ai.usage.output_tokens", tokens_out)]}
subprocess.run(["docker", "run", "-d", "--rm", "--name", NAME, "-p", f"{PORT}:5080", "-e", "ZO_ROOT_USER_EMAIL=root@example.com",
                "-e", "ZO_ROOT_USER_PASSWORD=Complexpass#123", "-e", "ZO_TELEMETRY=false", IMG], check=True, stdout=subprocess.DEVNULL)
try:
    for _ in range(60):
        if call("GET", "/healthz")[0] == 200: break
        time.sleep(1)
    time.sleep(3)
    names = ["jev-1.14.0", "jev-1.16.0", "jev-latest", "jev-mini"]
    builtin = json.loads(call("GET", "/api/default/llm/models")[1])
    found = [m for m in (builtin if isinstance(builtin, list) else next(v for v in builtin.values() if isinstance(v, list))) if "jev" in json.dumps(m).lower()]
    print("built-in definitions that name jev:", json.dumps(found)[:900])
    send = lambda first: call("POST", "/api/default/v1/traces", {"resourceSpans": [{"resource": {"attributes": [attribute("service.name", "agentgateway")]},
                              "scopeSpans": [{"spans": [span(first + i, m, 1_000_000, 1_000_000) for i, m in enumerate(names)]}]}]})
    print("spans before the push:", send(1)[0]); time.sleep(3)
    print("definition:", call("POST", "/api/default/llm/models", {"name": "TypeSafe Jev", "match_pattern": PATTERN, "enabled": True, "description": "list price",
          "tiers": [{"name": "Default", "prices": {"input": 4.2e-08, "output": 0}}]})[0]); time.sleep(3)
    print("spans after the push:", send(101)[0])
    end = time.time() + 40; rows = []
    while time.time() < end and len(rows) < 8:
        time.sleep(2); now = time.time_ns() // 1000
        status, body = call("POST", "/api/default/_search?type=traces", {"query": {"sql": 'SELECT * FROM "default"', "start_time": now - 6 * 10**8, "end_time": now, "from": 0, "size": 50}})
        rows = json.loads(body).get("hits", []) if status == 200 else []
    for r in sorted(rows, key=lambda r: r["trace_id"]):
        print("after " if int(r["trace_id"], 16) > 100 else "before", r["gen_ai_response_model"], "cost", r.get("gen_ai_usage_cost"), "status", r.get("gen_ai_usage_cost_status"))
    priced = [r for r in rows if int(r["trace_id"], 16) in (101, 102, 103)]
    ok = len(priced) == 3 and all(abs(r.get("gen_ai_usage_cost", 0) - 0.042) < 1e-9 for r in priced)
    print("1,000,000 input tokens at 4.2e-08 cost $0.042, so the unit is per token:", ok)
    sys.exit(not ok)
finally:
    subprocess.run(["docker", "rm", "-f", NAME], stdout=subprocess.DEVNULL)
