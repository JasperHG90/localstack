"""Fake provider and OTLP sink. Keeps each body; GET /log returns and clears them."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG, SPANS = [], []
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, body, kind="application/json"):
        self.send_response(200); self.send_header("content-type", kind); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        src = SPANS if self.path == "/spans" else LOG
        body = json.dumps(src).encode(); src.clear(); self.out(body)
    def body(self):
        if self.headers.get("transfer-encoding") != "chunked": return self.rfile.read(int(self.headers.get("content-length") or 0))
        data = b""
        while n := int(self.rfile.readline(), 16): data += self.rfile.read(n); self.rfile.readline()
        self.rfile.readline(); return data
    def do_POST(self):
        raw = self.body()
        if "traces" in self.path: SPANS.append(raw.decode("latin-1")); return self.out(b"{}")
        LOG.append({"path": self.path, "key": self.headers.get("authorization", ""), "body": raw.decode()})
        req = json.loads(raw)
        if "embeddings" in self.path: return self.out(json.dumps({"object": "list", "model": "m", "data": [{"object": "embedding", "index": 0, "embedding": [0.1]}], "usage": {"prompt_tokens": 1, "total_tokens": 1}}).encode())
        if req.get("stream"):
            chunk = lambda d, f=None: b"data: " + json.dumps({"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}).encode() + b"\n\n"
            return self.out(chunk({"role": "assistant", "content": "ok"}) + chunk({}, "stop") + b"data: [DONE]\n\n", "text/event-stream")
        if self.path.endswith("/messages"): return self.out(json.dumps({"id": "m", "type": "message", "role": "assistant", "model": "m", "content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}}).encode())
        if self.path.endswith("/responses"): return self.out(json.dumps({"id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "m", "output": [{"type": "message", "id": "x", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "ok", "annotations": []}]}], "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}).encode())
        self.out(json.dumps({"id": "c", "object": "chat.completion", "created": 1, "model": "m", "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode())
ThreadingHTTPServer(("0.0.0.0", 9001), H).serve_forever()
