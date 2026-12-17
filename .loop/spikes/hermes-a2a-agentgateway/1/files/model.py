"""A fake model that answers with what it was sent: the tools, and every user message."""
import http.server, json, re
class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, raw, ctype="application/json"):
        self.send_response(200); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self): self.send(json.dumps({"data": [{"id": "fake"}]}).encode())
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "messages" not in req: return self.send(b"{}")
        seen = re.findall(r"WORD-\w+", json.dumps([m for m in req["messages"] if m["role"] == "user"]))
        text = "seen " + ",".join(dict.fromkeys(seen)) + " tools " + ",".join(sorted(t["function"]["name"] for t in req.get("tools", [])))
        text += " | " + " ".join(re.findall(r"(?m)^\s*[-*]?\s*`?(\w+)`?:", next((t["function"]["description"] for t in req.get("tools", []) if t["function"]["name"] == "tool_search"), ""))) if "WORD-TOOLS" in text else ""
        if "WORD-TOOLS" in text: text += " | saved memory in the prompt: " + str([w for w in ("WORD-MEMORY", "WORD-USERFILE") if w in json.dumps(req["messages"])])
        base = {"id": "x", "model": "fake", "created": 1}; usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        msg = {"role": "assistant", "content": text}
        if not req.get("stream"):
            return self.send(json.dumps({**base, "object": "chat.completion", "usage": usage, "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}]}).encode())
        parts = [{"choices": [{"index": 0, "delta": msg, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": usage}]
        self.send(b"".join(b"data: " + json.dumps({**base, "object": "chat.completion.chunk", **p}).encode() + b"\n\n" for p in parts) + b"data: [DONE]\n\n", "text/event-stream")
http.server.ThreadingHTTPServer(("0.0.0.0", 9999), Fake).serve_forever()
