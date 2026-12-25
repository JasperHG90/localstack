"""Fake OpenAI-compatible gateway: logs every request, answers chat completions.

Logs one JSON line per request to stdout (method, path, header names, the
x-ai-eg-model header, the body's model and stream flags). Answers
/chat/completions with a short text reply, streamed as SSE when asked.
"""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPLY = "FAKEGW-ANSWER: the stream looks healthy."
# On a turn's first call, ask for these tools (when offered) so the capture sees
# the agent run an OpenObserve MCP tool and its docs fetcher.
SCRIPTED = [("o2_SearchSQL", {"request_body": {"query": {"sql": "SELECT count(*) AS n FROM \"spike\"", "start_time": 0, "end_time": 4102444800000000, "size": 1}}}), ("fetch_openobserve_docs", {"path": "/user-guide/alerts"})]


def tool_calls(body):
    if any(m.get("role") == "tool" for m in body.get("messages") or []):
        return []
    offered = {t.get("function", {}).get("name") for t in body.get("tools") or []}
    return [{"index": i, "id": f"call_{i}", "type": "function",
             "function": {"name": n, "arguments": json.dumps(a)}}
            for i, (n, a) in enumerate((n, a) for n, a in SCRIPTED if n in offered)]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _body(self):
        n = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            return {}

    def _log(self, body):
        print(json.dumps({
            "method": self.command, "path": self.path,
            "headers": sorted(k.lower() for k in self.headers.keys()),
            "x-ai-eg-model": self.headers.get("x-ai-eg-model"),
            "auth_scheme": (self.headers.get("authorization") or "").split(" ")[0],
            "model": body.get("model"), "stream": body.get("stream"),
            "n_messages": len(body.get("messages") or []),
            "n_tools": len(body.get("tools") or []),
            "tools": [t.get("function", {}).get("name") for t in body.get("tools") or []],
            "roles": [m.get("role") for m in body.get("messages") or []],
        }), flush=True)

    def do_GET(self):
        self._log({})
        out = json.dumps({"object": "list", "data": [{"id": "fake-model", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_POST(self):
        body = self._body()
        self._log(body)
        model = body.get("model") or "fake-model"
        now = int(time.time())
        if not body.get("stream"):
            out = json.dumps({
                "id": "cmpl-1", "object": "chat.completion", "created": now, "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": REPLY}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18},
            }).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("connection", "close")
        self.end_headers()
        base = {"id": "cmpl-1", "object": "chat.completion.chunk", "created": now, "model": model}
        calls = tool_calls(body)
        chunks = [
            {"index": 0, "delta": {"role": "assistant", "tool_calls": calls}, "finish_reason": None},
            {"index": 0, "delta": {}, "finish_reason": "tool_calls"},
        ] if calls else [
            {"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None},
            {"index": 0, "delta": {"content": REPLY}, "finish_reason": None},
            {"index": 0, "delta": {}, "finish_reason": "stop"},
        ]
        for c in chunks:
            self.wfile.write(f"data: {json.dumps({**base, 'choices': [c]})}\n\n".encode())
        usage = {**base, "choices": [],
                 "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18}}
        self.wfile.write(f"data: {json.dumps(usage)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        self.close_connection = True


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
