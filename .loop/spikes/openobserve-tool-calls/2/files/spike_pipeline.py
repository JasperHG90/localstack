"""Spike: can an OpenObserve v1.2.0 realtime pipeline with a VRL function turn the tool calls in a
Bifrost chat span's gen_ai.output.messages into execute_tool rows the Session view counts?

Local docker only (container tc-o2, the production image digest), invented data only.
Exits 0 when the session's spans hold one execute_tool row per requested tool call, the chat span
is kept unchanged (tokens and cost not doubled), and a reply without tool calls adds no rows.
"""
import base64, json, os, secrets, sys, time, urllib.error, urllib.request, urllib.parse

O2 = os.environ.get("O2", "http://127.0.0.1:15481")
ROOT = ("root@example.com", "Complexpass#123")
ORG = "default"
HERE = os.path.dirname(os.path.abspath(__file__))
VRL = open(os.path.join(HERE, "tool_rows.vrl")).read()
ok = []

def call(method, path, body=None, raw=None, ctype="application/json"):
    req = urllib.request.Request(O2 + path, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{ROOT[0]}:{ROOT[1]}".encode()).decode())
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, data=data, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:400]}", flush=True)

def attr(k, v):
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    return {"key": k, "value": {"stringValue": v}}

def span(trace, sid, parent, name, kind, t0, t1, attrs):
    return {"traceId": trace, "spanId": sid, "parentSpanId": parent, "name": name, "kind": kind,
            "startTimeUnixNano": str(t0), "endTimeUnixNano": str(t1),
            "attributes": [attr(k, v) for k, v in attrs.items()], "status": {}}

def send(spans):
    body = {"resourceSpans": [{"resource": {"attributes": [attr("service.name", "bifrost")]},
                               "scopeSpans": [{"scope": {"name": "bifrost"}, "spans": spans}]}]}
    return call("POST", f"/api/{ORG}/v1/traces", body)

def search(sql):
    n = time.time_ns() // 1000
    s, b = call("POST", f"/api/{ORG}/_search?type=traces", {"query": {
        "sql": sql, "start_time": n - 3600_000_000, "end_time": n + 600_000_000, "from": 0, "size": 500}})
    return json.loads(b).get("hits", []) if s == 200 else (print("search", s, b[:300]) or [])

def chat_attrs(session, tool_calls, tokens):
    out = [{"role": "assistant", "content": "", "tool_calls": [
        {"id": cid, "name": nm, "type": "function", "args": json.dumps({"query": "invented"})}
        for cid, nm in tool_calls]}]
    return {"gen_ai.operation.name": "chat", "gen_ai.request.model": "invented-model",
            "gen_ai.output.messages": json.dumps(out),
            "gen_ai.input.messages": json.dumps([{"role": "user", "content": "invented question"}]),
            "gen_ai.usage.input_tokens": tokens, "gen_ai.usage.output_tokens": tokens,
            "gen_ai.usage.total_tokens": 2 * tokens,
            "traceloop.association.properties.session_id": session,
            "bifrost.virtual_key.name": "invented-agent"}

def main():
    s, b = call("POST", f"/api/{ORG}/functions", {"name": "tool_rows", "function": VRL, "params": "row", "transType": 0})
    check("create VRL function", s == 200, f"{s} {b}")
    pipe = {"name": "tool_rows", "description": "spike", "source": {"source_type": "realtime"},
            "nodes": [
                {"id": "in", "io_type": "input", "position": {"x": 0, "y": 0},
                 "data": {"node_type": "stream", "org_id": ORG, "stream_name": "default", "stream_type": "traces"}},
                {"id": "fn", "io_type": "default", "position": {"x": 0, "y": 100},
                 "data": {"node_type": "function", "name": "tool_rows", "after_flatten": True}},
                {"id": "out", "io_type": "output", "position": {"x": 0, "y": 200},
                 "data": {"node_type": "stream", "org_id": ORG, "stream_name": "default", "stream_type": "traces"}}],
            "edges": [{"id": "ein-fn", "source": "in", "target": "fn"}, {"id": "efn-out", "source": "fn", "target": "out"}]}
    s, b = call("POST", f"/api/{ORG}/pipelines", pipe)
    check("create realtime traces pipeline", s == 200, f"{s} {b}")

    session = "s-invented-" + secrets.token_hex(4)
    now = time.time_ns()
    ta, tb = secrets.token_hex(16), secrets.token_hex(16)
    ra, ca, rb, cb = (secrets.token_hex(8) for _ in range(4))
    spans = [
        span(ta, ra, "", "/v1/chat/completions", 2, now, now + 900_000_000, {"http.method": "POST"}),
        span(ta, ca, ra, "chat invented-model", 3, now + 10_000_000, now + 800_000_000,
             chat_attrs(session, [("call_inv_1", "viking_search"), ("call_inv_2", "viking_read")], 10)),
        span(tb, rb, "", "/v1/chat/completions", 2, now + 2_000_000_000, now + 2_900_000_000, {"http.method": "POST"}),
        span(tb, cb, rb, "chat invented-model", 3, now + 2_010_000_000, now + 2_800_000_000, chat_attrs(session, [], 7)),
    ]
    s, b = send(spans)
    check("OTLP ingest", s == 200, f"{s} {b[:200]}")
    time.sleep(15)

    rows = search(f"SELECT * FROM \"default\" WHERE trace_id IN ('{ta}', '{tb}')")
    tools = [r for r in rows if r.get("gen_ai_operation_name") == "execute_tool"]
    chats = [r for r in rows if r.get("gen_ai_operation_name") == "chat"]
    print("rows:", len(rows), "tools:", len(tools), "chats:", len(chats))
    for r in tools:
        print("  tool row:", {k: r.get(k) for k in ("trace_id", "span_id", "reference_parent_span_id",
              "operation_name", "gen_ai_tool_name", "gen_ai_tool_call_id", "gen_ai_conversation_id", "gen_ai_agent_name")})
    check("two execute_tool rows for the two-call reply", len([t for t in tools if t["trace_id"] == ta]) == 2)
    check("no execute_tool rows for the reply without tool calls", not [t for t in tools if t["trace_id"] == tb])
    check("tool rows parented on the chat span", all(t.get("reference_parent_span_id") == ca for t in tools if t["trace_id"] == ta))
    check("tool names", sorted(t.get("gen_ai_tool_name") for t in tools) == ["viking_read", "viking_search"])
    check("chat spans kept, tokens not doubled", len(chats) == 2 and sum(int(c.get("gen_ai_usage_total_tokens") or 0) for c in chats) == 34,
          [c.get("gen_ai_usage_total_tokens") for c in chats])

    n = time.time_ns() // 1000
    w = {"start_time": n - 3600_000_000, "end_time": n + 600_000_000}
    s, b = call("GET", f"/api/{ORG}/default/traces/session?" + urllib.parse.urlencode({**w, "from": 0, "size": 25, "sort_by": "end_time", "sort_order": "desc"}))
    hits = json.loads(b).get("hits", []) if s == 200 else []
    mine = [h for h in hits if h.get("session_id") == session]
    print("session list row:", json.dumps(mine)[:600])
    check("session list has the session with 2 traces", mine and mine[0].get("trace_count") == 2, mine[:1])
    s, b = call("GET", f"/api/{ORG}/default/traces/session/details?" + urllib.parse.urlencode({**w, "session_id": session, "from": 0, "size": 1000}))
    print("session details:", s, b[:800])
    return 0 if all(ok) else 1

if __name__ == "__main__":
    sys.exit(main())
