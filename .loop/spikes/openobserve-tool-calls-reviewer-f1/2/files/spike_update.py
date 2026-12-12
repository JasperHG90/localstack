"""Spike openobserve-tool-calls-reviewer-f1: on OpenObserve v1.2.0 (production digest, local docker,
invented data), does a PUT to a function that a running realtime traces pipeline already uses reach
the spans ingested after it, and how long does that take?"""
import json, secrets, sys, time
import spike_pipeline as s

def fn(version):
    return f'.fn_version = "{version}"\n.'

def send_one():
    now = time.time_ns(); t = secrets.token_hex(16)
    st, _ = s.send([s.span(t, secrets.token_hex(8), "", "/v1/chat/completions", 2, now, now + 900000000, {"http.method": "POST"})])
    return t

def version_of(trace, tries=30):
    for _ in range(tries):
        rows = s.search(f"SELECT * FROM \"default\" WHERE trace_id = '{trace}'")
        if rows:
            return rows[0].get("fn_version")
        time.sleep(2)
    return "missing"

st, b = s.call("POST", "/api/default/functions", {"name": "probe", "function": fn("v1"), "params": "row", "transType": 0})
s.check("create function v1", st == 200, b)
pipe = {"name": "p", "description": "x", "source": {"source_type": "realtime"}, "nodes": [
    {"id": "in", "io_type": "input", "position": {"x": 0, "y": 0}, "data": {"node_type": "stream", "org_id": "default", "stream_name": "default", "stream_type": "traces"}},
    {"id": "fn", "io_type": "default", "position": {"x": 0, "y": 1}, "data": {"node_type": "function", "name": "probe", "after_flatten": True}},
    {"id": "out", "io_type": "output", "position": {"x": 0, "y": 2}, "data": {"node_type": "stream", "org_id": "default", "stream_name": "default", "stream_type": "traces"}}],
    "edges": [{"id": "a", "source": "in", "target": "fn"}, {"id": "b", "source": "fn", "target": "out"}]}
st, b = s.call("POST", "/api/default/pipelines", pipe)
s.check("create pipeline", st == 200, b)
time.sleep(6)
s.check("span before the edit runs v1", version_of(send_one()) == "v1")

st, b = s.call("PUT", "/api/default/functions/probe", {"name": "probe", "function": fn("v2"), "params": "row", "transType": 0})
s.check("PUT function v2", st == 200, b)
seen = {}
for delay in (0, 2, 5, 10, 20, 40):
    time.sleep(delay)
    v = version_of(send_one())
    seen[delay] = v
    print(f"span sent {delay}s after the previous probe: fn_version={v}", flush=True)
    if v == "v2":
        break
s.check("a span after the edit runs v2", "v2" in seen.values(), seen)
sys.exit(0 if all(s.ok) else 1)
