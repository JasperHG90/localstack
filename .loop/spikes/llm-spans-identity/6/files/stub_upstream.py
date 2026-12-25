"""Stub upstream for Bifrost (invented data): OpenAI-compatible and Ollama-native chat, embeddings,
each streamed when the request sets stream=true (SSE for /v1/chat/completions, NDJSON for /api/chat,
SSE for /v1/messages and /v1/responses in case Bifrost forwards those shapes).

Model "fail-model" answers 500 so a failed call can be traced.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPLY = "A spike is a short experiment."
PARTS = ["A spike ", "is a short ", "experiment."]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _stream(self, chunks, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        for c in chunks:
            self.wfile.write(c.encode())
            self.wfile.flush()
            time.sleep(0.02)
        self.close_connection = True

    def do_GET(self):
        print("GET", self.path, flush=True)
        names = ["inkling-2-small", "deepseek-v4.1-flash", "clef:27b", "fail-model", "embedding"]
        if self.path.startswith("/api/tags"):
            self._send({"models": [{"name": n, "model": n} for n in names]})
        else:
            self._send({"object": "list", "data": [{"id": n, "object": "model", "owned_by": "stub"} for n in names]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        model = req.get("model", "unknown")
        stream = bool(req.get("stream"))
        print("POST", self.path, model, "stream" if stream else "", flush=True)
        if model == "fail-model":
            self._send({"error": {"message": "stub upstream failure", "type": "server_error"}}, 500)
        elif "embed" in self.path:
            inputs = req.get("input")
            n = len(inputs) if isinstance(inputs, list) else 1
            self._send({"object": "list", "model": model,
                        "data": [{"object": "embedding", "index": i, "embedding": [0.1, 0.2, 0.3]} for i in range(n)],
                        "usage": {"prompt_tokens": 5, "total_tokens": 5}})
        elif self.path.startswith("/api/chat"):
            if stream:
                lines = [json.dumps({"model": model, "created_at": "2026-12-10T00:00:00Z",
                                     "message": {"role": "assistant", "content": p}, "done": False}) + "\n"
                         for p in PARTS]
                lines.append(json.dumps({"model": model, "created_at": "2026-12-10T00:00:00Z",
                                         "message": {"role": "assistant", "content": ""}, "done": True,
                                         "done_reason": "stop", "prompt_eval_count": 11, "eval_count": 7}) + "\n")
                self._stream(lines, "application/x-ndjson")
            else:
                self._send({"model": model, "created_at": "2026-12-10T00:00:00Z",
                            "message": {"role": "assistant", "content": REPLY}, "done": True, "done_reason": "stop",
                            "prompt_eval_count": 11, "eval_count": 7})
        elif self.path.endswith("/messages"):
            if stream:
                ev = [("message_start", {"type": "message_start", "message": {
                    "id": "msg_stub0001", "type": "message", "role": "assistant", "model": model, "content": [],
                    "stop_reason": None, "usage": {"input_tokens": 11, "output_tokens": 0}}}),
                      ("content_block_start", {"type": "content_block_start", "index": 0,
                                               "content_block": {"type": "text", "text": ""}})]
                ev += [("content_block_delta", {"type": "content_block_delta", "index": 0,
                                                "delta": {"type": "text_delta", "text": p}}) for p in PARTS]
                ev += [("content_block_stop", {"type": "content_block_stop", "index": 0}),
                       ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
                                          "usage": {"output_tokens": 7}}),
                       ("message_stop", {"type": "message_stop"})]
                self._stream([f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in ev], "text/event-stream")
            else:
                self._send({"id": "msg_stub0001", "type": "message", "role": "assistant", "model": model,
                            "content": [{"type": "text", "text": REPLY}], "stop_reason": "end_turn",
                            "usage": {"input_tokens": 11, "output_tokens": 7}})
        elif self.path.endswith("/responses"):
            self._send({"error": {"message": "stub: responses not implemented"}}, 501)
        else:
            if stream:
                base = {"id": "chatcmpl-stub0001", "object": "chat.completion.chunk", "created": int(time.time()),
                        "model": model}
                chunks = [dict(base, choices=[{"index": 0, "delta": {"role": "assistant", "content": ""},
                                               "finish_reason": None}])]
                chunks += [dict(base, choices=[{"index": 0, "delta": {"content": p}, "finish_reason": None}])
                           for p in PARTS]
                chunks.append(dict(base, choices=[{"index": 0, "delta": {}, "finish_reason": "stop"}]))
                chunks.append(dict(base, choices=[],
                                   usage={"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}))
                self._stream([f"data: {json.dumps(c)}\n\n" for c in chunks] + ["data: [DONE]\n\n"],
                             "text/event-stream")
            else:
                self._send({
                    "id": "chatcmpl-stub0001", "object": "chat.completion", "created": int(time.time()),
                    "model": model,
                    "choices": [{"index": 0, "finish_reason": "stop",
                                 "message": {"role": "assistant", "content": REPLY}}],
                    "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
                })


ThreadingHTTPServer(("127.0.0.1", 9000), H).serve_forever()
