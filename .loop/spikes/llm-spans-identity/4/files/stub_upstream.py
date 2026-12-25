"""Stub upstream for Bifrost (invented data): OpenAI-compatible and Ollama-native chat, embeddings.

Model "fail-model" answers 500 so a failed call can be traced.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

REPLY = "A spike is a short experiment."


class H(BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        print("GET", self.path, flush=True)
        names = ["inkling-2-small", "deepseek-v4.1-flash", "gpt-oss:120b", "clef:27b", "fail-model", "embedding"]
        if self.path.startswith("/api/tags"):
            self._send({"models": [{"name": n, "model": n} for n in names]})
        else:
            self._send({"object": "list", "data": [{"id": n, "object": "model", "owned_by": "stub"} for n in names]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        model = req.get("model", "unknown")
        print("POST", self.path, model, flush=True)
        if model == "fail-model":
            self._send({"error": {"message": "stub upstream failure", "type": "server_error"}}, 500)
        elif "embed" in self.path:
            inputs = req.get("input")
            n = len(inputs) if isinstance(inputs, list) else 1
            self._send({"object": "list", "model": model,
                        "data": [{"object": "embedding", "index": i, "embedding": [0.1, 0.2, 0.3]} for i in range(n)],
                        "usage": {"prompt_tokens": 5, "total_tokens": 5}})
        elif self.path.startswith("/api/chat"):
            self._send({"model": model, "created_at": "2026-12-10T00:00:00Z",
                        "message": {"role": "assistant", "content": REPLY}, "done": True, "done_reason": "stop",
                        "prompt_eval_count": 11, "eval_count": 7})
        else:
            self._send({
                "id": "chatcmpl-stub0001", "object": "chat.completion", "created": int(time.time()), "model": model,
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": REPLY}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
            })


HTTPServer(("127.0.0.1", 9000), H).serve_forever()
