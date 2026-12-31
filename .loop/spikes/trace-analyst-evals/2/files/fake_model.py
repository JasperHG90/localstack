"""Fake OpenAI-compatible server: a judge call (strict json_schema or 'JUDGE' in the text) answers a score, anything else an echo."""
import json, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, o):
        b = json.dumps(o).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.send({"object": "list", "data": [{"id": "fake", "object": "model"}]})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        text = json.dumps(body.get("messages"))
        judge = "JUDGE" in text
        print("CALL", "judge" if judge else "task", json.dumps(body)[:1500], flush=True)
        out = json.dumps({"score": 0.25 if "answer by fake-a" in text else 0.75, "reasoning": "fake"}) if judge else "answer by " + body["model"]
        self.send({"id": "x", "object": "chat.completion", "created": 1, "model": body.get("model", "fake"),
          "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": out}}],
          "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}})
ThreadingHTTPServer(("127.0.0.1", 18080), H).serve_forever()
