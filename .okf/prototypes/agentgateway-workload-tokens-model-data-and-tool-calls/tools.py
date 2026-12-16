"""Tool-call histories sent through the gateway, read back by the lab's own pipeline on the lab's OpenObserve image."""
from lib import *
REPO = "../../../deployments/applications/openobserve/gen_ai/"
A = {"authorization": "Basic " + base64.b64encode(b"root@example.com:Local-only-1").decode()}
def oo(m, p, b=None): return http(m, OO + "/api/default" + p, b, A)
print("agent mapping", oo("PUT", "/settings/gen_ai/agent_mapping", json.load(open(REPO + "agent_mapping.json")))[0])
H = bear(mint("hermes", "hermes")); T = [{"type": "function", "function": {"name": n, "parameters": {"type": "object"}}} for n in ("get_weather", "get_time")]
def tc(i, n, a): return {"id": i, "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
def asks(*c): return {"role": "assistant", "content": None, "tool_calls": list(c)}
def ans(i, t): return {"role": "tool", "tool_call_id": i, "content": t}
U = {"role": "user", "content": "q"}
def use(i, n, a): return {"type": "tool_use", "id": i, "name": n, "input": a}
def res(i, t): return {"type": "tool_result", "tool_use_id": i, "content": t}
AT = [{"name": n, "input_schema": {"type": "object"}} for n in ("Bash", "Read")]
o = lambda ms, **k: ("/v1/chat/completions", {"model": "ollama/big", "messages": ms, "tools": T, **k})
a = lambda ms, **k: ("/anthropic/v1/messages", {"model": "ollama/big", "max_tokens": 99, "messages": ms, "tools": AT, "system": [{"type": "text", "text": "s", "cache_control": {"type": "ephemeral"}}], **k})
CASES = {
 "openai-parallel": (*o([U, asks(tc("old", "get_time", {})), ans("old", "x"), asks(tc("a1", "get_weather", {"city": "Paris"}), tc("a2", "get_time", {"tz": 'quo"te'})), ans("a2", "noon"), ans("a1", "18C\nline")]), 2),
 "openai-stream": (*o([U, asks(tc("b1", "get_weather", {})), ans("b1", "ok")], stream=True), 1),
 "openai-no-new-result": (*o([U, asks(tc("c1", "get_time", {})), ans("c1", "x"), {"role": "assistant", "content": "done"}, U]), 0),
 "openai-first-turn": (*o([U]), 0),
 "openai-1mb": (*o([{"role": "user", "content": "x" * 1000}] * 1000 + [asks(tc("d1", "get_weather", {})), ans("d1", "big")]), 1),
 "openai-3mb": (*o([{"role": "user", "content": "x" * 1000}] * 3000 + [asks(tc("e1", "get_weather", {})), ans("e1", "bigger")]), 1),
 "openai-list-content": (*o([U, asks(tc("f1", "get_weather", {})), {"role": "tool", "tool_call_id": "f1", "content": [{"type": "text", "text": "listed"}]}]), 1),
 "claude-parallel": (*a([U, {"role": "assistant", "content": [{"type": "text", "text": "ok"}, use("t1", "Bash", {"command": "ls"}), use("t2", "Read", {"file_path": "/a"})]}, {"role": "user", "content": [res("t1", "files"), res("t2", [{"type": "text", "text": "body"}]), {"type": "text", "text": "reminder"}]}], stream=True), 2),
 "claude-thinking": (*a([U, {"role": "assistant", "content": [{"type": "thinking", "thinking": "hm", "signature": "s"}, use("g1", "Bash", {"command": "pwd"})]}, {"role": "user", "content": [res("g1", "/")]}]), 1),
 "claude-empty-result": (*a([U, {"role": "assistant", "content": [use("h1", "Bash", {"command": "true"})]}, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "h1"}]}]), 1),
 "claude-empty-native": (*a([U, {"role": "assistant", "content": [use("k1", "Bash", {"command": "true"})]}, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "k1"}]}], model="ollama/native"), 1),
 "claude-empty-string": (*a([U, {"role": "assistant", "content": [use("l1", "Bash", {"command": "true"})]}, {"role": "user", "content": [res("l1", "")]}], model="ollama/native"), 1),
 "responses-api": ("/v1/responses", {"model": "ollama/big", "input": [{"role": "user", "content": "q"}, {"type": "function_call", "call_id": "r1", "name": "get_time", "arguments": "{}"}, {"type": "function_call_output", "call_id": "r1", "output": "noon"}], "tools": [{"type": "function", "name": "get_time", "parameters": {"type": "object"}}]}, 1)}
pipe = json.load(open(REPO + "tool_calls_pipeline.json")); t0 = int(time.time() * 1e6) - 60_000_000
for n in pipe["nodes"]:
    if n["data"]["node_type"] == "query": n["data"]["query_condition"]["sql"] = open(REPO + "tool_calls.sql").read(); n["data"]["delay"] = 1; n["data"]["start_at"] = t0
for n, (p, b, want) in CASES.items():
    s, r = http("POST", GW + p, b, {**H, "x-session-id": n}); print(f"sent {n} | {len(json.dumps(b)) // 1000} kB | {s} {'' if s == 200 else r[:200]}")
def q(sql, t1=None):
    s, b = oo("POST", "/_search?type=traces", {"query": {"sql": sql, "start_time": t0, "end_time": t1 or int(time.time() * 1e6), "from": 0, "size": 500}})
    return J(b).get("hits", []) if s == 200 else print("query", s, b[:300]) or []
for _ in range(30):
    time.sleep(2); ch = {x["gen_ai_conversation_id"]: x for x in q("select * from \"default\" where gen_ai_operation_name = 'chat'")}
    if len(ch) >= len(CASES): break
for n in CASES:
    x = ch.get(n, {}); print(f"chat span {n} | agent {x.get('gen_ai_agent_name')} | cost {x.get('gen_ai_usage_cost')} | context {x.get('context_limit')} | input messages {len(str(x.get('gen_ai_input_messages') or ''))} chars | output {str(x.get('gen_ai_output_messages'))[:230]}")
print("pipeline from git", oo("POST", "/pipelines", pipe)[0], "(only its 10 minute delay shortened to 1)")
for _ in range(60):
    time.sleep(5); rows = q("select * from \"default\" where gen_ai_operation_name = 'execute_tool'")
    if len(rows) >= sum(c[2] for c in CASES.values()) - 1: time.sleep(15); rows = q("select * from \"default\" where gen_ai_operation_name = 'execute_tool'"); break
for n, (_, _, want) in CASES.items():
    r = [x for x in rows if x["gen_ai_conversation_id"] == n]; print(f"{'OK ' if len(r) == want else 'BAD'} {n}: {len(r)} rows, {want} expected", [(x["gen_ai_tool_name"], x["gen_ai_tool_call_arguments"], x["gen_ai_tool_call_result"], x.get("gen_ai_agent_name"), x["reference_parent_span_id"] == ch[n]["span_id"]) for x in r])
s, b = oo("GET", f"/default/traces/session?start_time={t0}&end_time={int(time.time() * 1e6)}&from=0&size=50")
for x in J(b).get("hits", []): print("session", {k: v for k, v in x.items() if not isinstance(v, (list, dict))})
