"""Experiment: run one VRL file as a realtime traces pipeline function, send the spike's spans, print rows."""
import sys, json, time, secrets
import spike_pipeline as s
vrl = open(sys.argv[1]).read()
print(s.call("POST", "/api/default/functions", {"name": "f", "function": vrl, "params": "row", "transType": 0}))
pipe = {"name": "p", "description": "x", "source": {"source_type": "realtime"}, "nodes": [
  {"id": "in", "io_type": "input", "position": {"x": 0, "y": 0}, "data": {"node_type": "stream", "org_id": "default", "stream_name": "default", "stream_type": "traces"}},
  {"id": "fn", "io_type": "default", "position": {"x": 0, "y": 1}, "data": {"node_type": "function", "name": "f", "after_flatten": True}},
  {"id": "out", "io_type": "output", "position": {"x": 0, "y": 2}, "data": {"node_type": "stream", "org_id": "default", "stream_name": "default", "stream_type": "traces"}}],
  "edges": [{"id": "a", "source": "in", "target": "fn"}, {"id": "b", "source": "fn", "target": "out"}]}
print(s.call("POST", "/api/default/pipelines", pipe))
time.sleep(5)
now = time.time_ns(); t = secrets.token_hex(16); r, c = secrets.token_hex(8), secrets.token_hex(8)
print(s.send([s.span(t, r, "", "/v1/chat/completions", 2, now, now + 900000000, {"http.method": "POST"}),
              s.span(t, c, r, "chat m", 3, now + 10000000, now + 800000000, s.chat_attrs("s-x", [("call_a", "tool_a"), ("call_b", "tool_b")], 5))]))
time.sleep(12)
for row in s.search('SELECT * FROM "default"'):
    print({k: row.get(k) for k in ("span_id", "operation_name", "gen_ai_operation_name", "gen_ai_tool_name", "marker", "reference_parent_span_id")})
