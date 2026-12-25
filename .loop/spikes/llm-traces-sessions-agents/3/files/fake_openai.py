"""A canned OpenAI-compatible upstream: answers every chat completion with the same invented reply and usage."""

import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def _send(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        print("GET", self.path, flush=True)
        self._send({"object": "list", "data": [{"id": "gpt-4o-mini", "object": "model", "owned_by": "spike"}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        print("POST", self.path, req.get("model"), flush=True)
        self._send({
            "id": "chatcmpl-spike0001", "object": "chat.completion", "created": int(time.time()),
            "model": req.get("model", "gpt-4o-mini"),
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "A spike is a short experiment."}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
        })


HTTPServer(("127.0.0.1", 9000), H).serve_forever()
