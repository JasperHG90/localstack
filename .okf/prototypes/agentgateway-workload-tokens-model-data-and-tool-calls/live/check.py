"""Small real calls to Ollama Cloud and Gemini. Prints replies, never a key."""
import base64, json, os, struct, subprocess, sys, tempfile, zlib
sys.path.insert(0, "."); from lib import http, J
GW = "http://localhost:34400"
def png(rgb, n=64):
    def c(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return base64.b64encode(b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + c(b"IDAT", zlib.compress((b"\0" + bytes(rgb) * n) * n)) + c(b"IEND", b"")).decode()
RED = png((220, 20, 20)); T = [{"type": "function", "function": {"name": "get_weather", "description": "Weather for a city", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
U = {"role": "user", "content": "What is the weather in Paris? Use the tool."}
def ask(p, b, t=120): s, r = http("POST", GW + p, b, {}, t); return s, r
def msg(r): return ((J(r).get("choices") or [{}])[0].get("message") or {})
def short(x): return str(x).replace("\n", " ")[:260]
DS, GM = "ollama/deepseek-v4.1-flash", "ollama/gemma4:31b"
s, r = ask("/v1/chat/completions", {"model": DS, "messages": [{"role": "user", "content": "Reply with the word ready."}]}); print("chat |", s, short(msg(r).get("content") or r), J(r).get("usage"))
s, r = ask("/v1/chat/completions", {"model": DS, "stream": True, "stream_options": {"include_usage": True}, "messages": [{"role": "user", "content": "Count from 1 to 5."}]}); ev = [J(l[6:]) for l in r.splitlines() if l.startswith(b"data: {")]; print("chat stream |", s, len(ev), "events, text:", short("".join((c["choices"][0]["delta"].get("content") or "") for c in ev if c.get("choices"))), "usage:", next((e["usage"] for e in ev if e.get("usage")), None))
for m in (DS, GM, "gemini/gemini-flash-lite-latest"):
    s, r = ask("/v1/chat/completions", {"model": m, "messages": [U], "tools": T}); a = msg(r); c = a.get("tool_calls"); print(f"tool call {m} |", s, short(c or r))
    if c:
        s, r = ask("/v1/chat/completions", {"model": m, "tools": T, "messages": [U, a, *({"role": "tool", "tool_call_id": x["id"], "content": "18C, light rain"} for x in c)]}); print(f"tool result {m} |", s, short(msg(r).get("content") or r))
s, r = ask("/v1/responses", {"model": DS, "input": "Reply with the word ready."}); print("responses API |", s, short(J(r).get("output") or r))
s, r = ask("/anthropic/v1/messages", {"model": DS, "max_tokens": 400, "messages": [{"role": "user", "content": "Use the tool for Rome."}], "tools": [{"name": "get_weather", "description": "w", "input_schema": T[0]["function"]["parameters"]}]}); print("Claude format tool |", s, short([b for b in J(r).get("content", []) if b["type"] != "thinking"] or r))
for m in ("ollama/inkling-2-small", GM, "gemini/gemini-flash-lite-latest"):
    s, r = ask("/v1/chat/completions", {"model": m, "messages": [{"role": "user", "content": [{"type": "text", "text": "One word: what color is this image?"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + RED}}]}], **({"reasoning_effort": "none"} if "inkling" in m else {})}); print(f"image {m} |", s, short(msg(r).get("content") or r))
Q = {"tier": {"type": "choice", "instructions": "How complex is the request?", "criteria": {"SIMPLE": "greetings and lookups", "COMPLEX": "system design and proofs"}}}
for st in ("Hi there!", "Design a sharded database with a proof of its consistency."):
    for p in ("/v1/systemone", "/typesafe/v1/systemone"):
        s, r = ask(p, {"model": "ollama/clef:27b", "state": st, "questions": Q}); print(f"decision {p} | {st[:10]} |", s, short(J(r).get("answers") or r))
s, r = ask("/v1/decisions", {"model": "ollama/clef:27b", "input": "Hi there!", "questions": [{"name": "tier", "type": "choice", "instructions": "How complex?", "choices": [{"value": "SIMPLE"}, {"value": "COMPLEX"}]}]}); print("decision /v1/decisions |", s, short(r))
s, r = ask("/v1/chat/completions", {"model": "ollama/no-such-model", "messages": [U]}); print("unknown model |", s, short(r))
home = tempfile.mkdtemp()
env = {"PATH": os.environ["PATH"], "HOME": home, "ANTHROPIC_BASE_URL": GW + "/anthropic", "ANTHROPIC_API_KEY": "unused", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "ANTHROPIC_DEFAULT_HAIKU_MODEL": DS}
try:
    r = subprocess.run(["claude", "-p", "Run `echo spike-ok` with the Bash tool, then say what it printed.", "--model", DS, "--allowedTools", "Bash(echo:*)", "--max-turns", "4", "--output-format", "json"], env=env, cwd=home, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL); j = J(r.stdout)
    print("Claude Code |", {k: j.get(k) for k in ("result", "is_error", "num_turns")}, r.stderr[:150])
except subprocess.TimeoutExpired: print("Claude Code | timed out")
