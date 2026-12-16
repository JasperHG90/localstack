"""Canned model provider: records each call, streams slowly, asks for two tools when offered any."""
import json, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG, CTL = [], {}
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/_log": return self.out(LOG)
        LOG.clear(); CTL.clear()
        if self.path.startswith("/_fail/"): CTL["fail"] = self.path[7:]
        self.out({})
    def do_POST(self):
        raw = self.rfile.read(int(self.headers["content-length"])) if self.headers.get("content-length") else b""
        if "chunked" in (self.headers.get("transfer-encoding") or ""):
            while (n := int(self.rfile.readline().split(b";")[0], 16)): raw += self.rfile.read(n); self.rfile.readline()
            self.rfile.readline()
        j = json.loads(raw); LOG.append({"path": self.path, "auth": self.headers.get("authorization"), "model": j.get("model"), "bytes": len(raw)})
        if CTL.get("fail") and CTL["fail"] in (self.headers.get("authorization") or ""):
            self.send_response(429); self.send_header("content-length", "2"); self.end_headers(); self.wfile.write(b"{}"); return
        if self.path.split("?")[0].endswith("/messages"): return self.messages(j)
        if self.path.endswith("/embeddings"):
            return self.out({"object": "list", "model": j["model"], "data": [{"object": "embedding", "index": 0, "embedding": [.1, .2]}], "usage": {"prompt_tokens": 1, "total_tokens": 1}})
        calls = [{"index": i, "id": f"new{i}", "type": "function", "function": {"name": n, "arguments": json.dumps({"q": i})}} for i, n in enumerate(("get_weather", "get_time"))] if j.get("tools") else []
        u = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}; base = {"id": "c1", "created": 1, "model": j["model"]}; fin = "tool_calls" if calls else "stop"
        if not j.get("stream"):
            return self.out({**base, "object": "chat.completion", "choices": [{"index": 0, "finish_reason": fin, "message": {"role": "assistant", "content": "hi", **({"tool_calls": calls} if calls else {})}}], "usage": u})
        self.send_response(200); self.send_header("content-type", "text/event-stream"); self.send_header("connection", "close"); self.end_headers(); self.close_connection = True
        def ev(x): self.wfile.write(b"data: " + (x if isinstance(x, bytes) else json.dumps(x).encode()) + b"\n\n"); self.wfile.flush()
        def ch(d, f=None): return {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}
        for w in ("one ", "two ", "three "): ev(ch({"role": "assistant", "content": w})); time.sleep(.5)
        for c in calls: ev(ch({"tool_calls": [c]}))
        ev(ch({}, fin)); ev({**base, "object": "chat.completion.chunk", "choices": [], "usage": u}); ev(b"[DONE]")
def messages(self, j):
    """Anthropic format. Offered Bash and not yet answered, it asks for a silent command and a loud one."""
    last = j["messages"][-1]["content"]; LOG[-1]["last"] = last; LOG[-1]["headers"] = sorted(k.lower() for k in self.headers.keys())
    done = isinstance(last, list) and any(b["type"] == "tool_result" for b in last)
    bash = any(t.get("name") == "Bash" for t in j.get("tools") or []) and not done
    blocks = [{"type": "tool_use", "id": f"toolu_{c}", "name": "Bash", "input": {"command": x, "description": c}} for c, x in (("quiet", "true"), ("loud", "echo spike-says-hi"))] if bash else [{"type": "text", "text": "finished"}]
    m = {"id": "m1", "type": "message", "role": "assistant", "model": j["model"], "content": blocks, "stop_reason": "tool_use" if bash else "end_turn", "stop_sequence": None, "usage": {"input_tokens": 7, "output_tokens": 3}}
    if not j.get("stream"): return self.out(m)
    self.send_response(200); self.send_header("content-type", "text/event-stream"); self.send_header("connection", "close"); self.end_headers(); self.close_connection = True
    def ev(t, **k): self.wfile.write(f"event: {t}\ndata: {json.dumps({'type': t, **k})}\n\n".encode()); self.wfile.flush()
    ev("message_start", message={**m, "content": [], "stop_reason": None})
    for i, b in enumerate(blocks):
        tool = b["type"] == "tool_use"
        ev("content_block_start", index=i, content_block={**b, "input": {}} if tool else {"type": "text", "text": ""})
        ev("content_block_delta", index=i, delta={"type": "input_json_delta", "partial_json": json.dumps(b["input"])} if tool else {"type": "text_delta", "text": b["text"]})
        ev("content_block_stop", index=i)
    ev("message_delta", delta={"stop_reason": m["stop_reason"], "stop_sequence": None}, usage={"output_tokens": 3}); ev("message_stop")
H.messages = messages
ThreadingHTTPServer(("0.0.0.0", 9001), H).serve_forever()
#"0.0.0.0", 9001), H).serve_forever()
