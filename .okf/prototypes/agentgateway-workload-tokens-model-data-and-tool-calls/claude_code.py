"""The real Claude Code against the gateway, signed in with a Vault token from apiKeyHelper, with one silent and one loud tool."""
from lib import *
import os, subprocess, tempfile
A = {"authorization": "Basic " + base64.b64encode(b"root@example.com:Local-only-1").decode()}
http("GET", UP + "/_reset"); home = tempfile.mkdtemp(); tok = home + "/token"; open(tok, "w").write(mint("hermes", "hermes"))
env = {"PATH": os.environ["PATH"], "HOME": home, "ANTHROPIC_BASE_URL": GW + "/anthropic", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "ollama/native"}
t0 = int(time.time() * 1e6) - 5_000_000
r = subprocess.run(["claude", "-p", "run the commands", "--model", "ollama/native", "--allowedTools", "Bash", "--max-turns", "4", "--output-format", "json", "--settings", json.dumps({"apiKeyHelper": "cat " + tok})], env=env, cwd=home, capture_output=True, text=True, timeout=40, stdin=subprocess.DEVNULL)
j = J(r.stdout); print("exit", r.returncode, "|", {k: j.get(k) for k in ("result", "is_error", "num_turns")}, r.stderr[:300])
for x in J(http("GET", UP + "/_log")[1]):
    l = x.get("last"); print(x["path"], x["model"], x["bytes"], "bytes | results:", [{k: str(v)[:90] for k, v in b.items()} for b in l if b["type"] == "tool_result"] if isinstance(l, list) else l and str(l)[:80])
want = 2
for _ in range(50):
    time.sleep(5); s, b = http("POST", OO + "/api/default/_search?type=traces", {"query": {"sql": "select * from \"default\" where gen_ai_operation_name = 'execute_tool' and gen_ai_conversation_id = '%s'" % j.get("session_id"), "start_time": t0, "end_time": int(time.time() * 1e6), "from": 0, "size": 50}}, A)
    rows = J(b).get("hits", [])
    if len(rows) >= want: break
print(f"pipeline rows under Claude Code's own session id: {len(rows)}, {want} expected", [(x["gen_ai_tool_name"], x["gen_ai_tool_call_arguments"], x["gen_ai_tool_call_result"], x.get("gen_ai_agent_name")) for x in rows])
