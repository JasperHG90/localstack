"""Spike: an OpenObserve v1.2.0 realtime traces pipeline that keeps every span and adds one execute_tool
row per tool call in a Bifrost chat span's gen_ai.output.messages, through N branches (a VRL function
cannot fan one record out). Local docker only (production image digest), invented data only.

Pipeline: in -> out (every span unchanged); in -> chat-with-tool-calls condition -> fn_0..fn_{N-1}
(fn_i turns tool call i into an execute_tool row) -> execute_tool condition -> out.
"""
import json, os, sys, time, secrets, urllib.parse
import spike_pipeline as s

N = int(os.environ.get("BRANCHES", "8"))
HERE = os.path.dirname(os.path.abspath(__file__))
TMPL = open(os.path.join(HERE, "tool_call.vrl")).read()
STREAM = {"node_type": "stream", "org_id": "default", "stream_name": "default", "stream_type": "traces"}

def cond(column, op, value):
    return {"node_type": "condition", "version": 2, "conditions": {"filterType": "group", "logicalOperator": "AND", "conditions": [
        {"filterType": "condition", "column": column, "operator": op, "value": value, "logicalOperator": "AND"}]}}

def main():
    for i in range(N):
        st, b = s.call("POST", "/api/default/functions", {"name": f"tool_call_{i}", "function": TMPL.replace("__INDEX__", str(i)), "params": "row", "transType": 0})
        s.check(f"create function tool_call_{i}", st == 200, b)
    nodes = [{"id": "in", "io_type": "input", "position": {"x": 0, "y": 0}, "data": STREAM},
             {"id": "out", "io_type": "output", "position": {"x": 0, "y": 4}, "data": STREAM},
             {"id": "chat", "io_type": "default", "position": {"x": 1, "y": 1}, "data": cond("gen_ai_output_messages", "contains", "tool_calls")},
             {"id": "tool", "io_type": "default", "position": {"x": 1, "y": 3}, "data": cond("gen_ai_operation_name", "=", "execute_tool")}]
    edges = [{"id": "ein-out", "source": "in", "target": "out"}, {"id": "ein-chat", "source": "in", "target": "chat"},
             {"id": "etool-out", "source": "tool", "target": "out"}]
    for i in range(N):
        nodes.append({"id": f"fn{i}", "io_type": "default", "position": {"x": i, "y": 2}, "data": {"node_type": "function", "name": f"tool_call_{i}", "after_flatten": True}})
        edges += [{"id": f"echat-fn{i}", "source": "chat", "target": f"fn{i}"}, {"id": f"efn{i}-tool", "source": f"fn{i}", "target": "tool"}]
    st, b = s.call("POST", "/api/default/pipelines", {"name": "tool_calls", "description": "spike", "source": {"source_type": "realtime"}, "nodes": nodes, "edges": edges})
    s.check("create branched pipeline", st == 200, b)
    mapping = json.load(open(os.environ.get("AGENT_MAPPING", "/home/vscode/workspace/deployments/applications/openobserve/gen_ai/agent_mapping.json")))
    st, b = s.call("PUT", "/api/default/settings/gen_ai/agent_mapping", mapping)
    s.check("agent mapping from git", st == 200, b)
    time.sleep(6)

    session = "s-invented-" + secrets.token_hex(4)
    now = time.time_ns()
    ta, tb, tc = (secrets.token_hex(16) for _ in range(3))
    ra, ca, rb, cb, rc, cc = (secrets.token_hex(8) for _ in range(6))
    many = [(f"call_inv_m{k}", f"invented_tool_{k}") for k in range(N + 2)]
    st, b = s.send([
        s.span(ta, ra, "", "/v1/chat/completions", 2, now, now + 900000000, {"http.method": "POST"}),
        s.span(ta, ca, ra, "chat invented-model", 3, now + 10000000, now + 800000000,
               s.chat_attrs(session, [("call_inv_1", "viking_search"), ("call_inv_2", "viking_read")], 10)),
        s.span(tb, rb, "", "/v1/chat/completions", 2, now + 2000000000, now + 2900000000, {"http.method": "POST"}),
        s.span(tb, cb, rb, "chat invented-model", 3, now + 2010000000, now + 2800000000, s.chat_attrs(session, [], 7)),
        s.span(tc, rc, "", "/v1/chat/completions", 2, now + 4000000000, now + 4900000000, {"http.method": "POST"}),
        s.span(tc, cc, rc, "chat invented-model", 3, now + 4010000000, now + 4800000000, s.chat_attrs(session, many, 3)),
    ])
    s.check("OTLP ingest", st == 200, b)
    time.sleep(15)

    rows = s.search(f"SELECT * FROM \"default\" WHERE trace_id IN ('{ta}', '{tb}', '{tc}')")
    tools = [r for r in rows if r.get("gen_ai_operation_name") == "execute_tool"]
    chats = [r for r in rows if r.get("gen_ai_operation_name") == "chat"]
    roots = [r for r in rows if r.get("operation_name") == "/v1/chat/completions"]
    print(f"rows={len(rows)} roots={len(roots)} chats={len(chats)} tools={len(tools)}")
    for t in sorted(tools, key=lambda r: (r["trace_id"], r.get("gen_ai_tool_name") or "")):
        print("  ", t["trace_id"][:6], t.get("gen_ai_tool_name"), t.get("gen_ai_tool_call_id"), "parent ok" if t.get("reference_parent_span_id") in (ca, cc) else "PARENT?")
    s.check("every original span kept once", len(roots) == 3 and len(chats) == 3, (len(roots), len(chats)))
    s.check("chat tokens not doubled", sum(int(c.get("gen_ai_usage_total_tokens") or 0) for c in chats) == 40)
    s.check("two-call reply gives 2 execute_tool rows", sorted(t.get("gen_ai_tool_name") for t in tools if t["trace_id"] == ta) == ["viking_read", "viking_search"])
    s.check("reply without tool calls gives none", not [t for t in tools if t["trace_id"] == tb])
    s.check(f"a {N + 2}-call reply is capped at {N} rows", len([t for t in tools if t["trace_id"] == tc]) == N)
    s.check("tool rows parented on their chat span", all(t.get("reference_parent_span_id") == (ca if t["trace_id"] == ta else cc) for t in tools))
    s.check("tool rows carry the session id", all(t.get("gen_ai_conversation_id") == session for t in tools))
    s.check("tool rows carry the mapped agent", all(t.get("gen_ai_agent_name") == "invented-agent" for t in tools) and all(c.get("gen_ai_agent_name") == "invented-agent" for c in chats),
            sorted({str(t.get("gen_ai_agent_name")) for t in tools + chats}))
    s.check("no duplicate span ids", len({r["span_id"] for r in rows}) == len(rows))

    n = time.time_ns() // 1000
    w = {"start_time": n - 3600000000, "end_time": n + 600000000}
    st, b = s.call("GET", "/api/default/default/traces/session?" + urllib.parse.urlencode({**w, "from": 0, "size": 25, "sort_by": "end_time", "sort_order": "desc"}))
    mine = [h for h in (json.loads(b).get("hits", []) if st == 200 else []) if h.get("session_id") == session]
    s.check("session list: still 3 traces, tokens unchanged", mine and mine[0].get("trace_count") == 3 and mine[0].get("gen_ai_usage_total_tokens") == 40,
            {k: mine[0].get(k) for k in ("trace_count", "gen_ai_usage_total_tokens")} if mine else None)
    st, b = s.call("GET", "/api/default/default/traces/session/details?" + urllib.parse.urlencode({**w, "session_id": session, "from": 0, "size": 1000}))
    ids = sorted(h["trace_id"] for h in json.loads(b).get("hits", [])) if st == 200 else []
    s.check("session details lists the 3 traces", ids == sorted([ta, tb, tc]), len(ids))
    # The Session view then loads the spans of those traces and counts gen_ai_operation_name = execute_tool.
    view = s.search(f"SELECT * FROM \"default\" WHERE trace_id IN ({', '.join(repr(i) for i in ids)})")
    count = len([r for r in view if str(r.get("gen_ai_operation_name", "")).lower() == "execute_tool"])
    s.check(f"Session view tool call count would be {2 + N}", count == 2 + N, count)
    return 0 if all(s.ok) else 1

if __name__ == "__main__":
    sys.exit(main())
