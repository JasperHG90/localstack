"""Stand-in for Bifrost on 127.0.0.1:8080. Logs every request (with the
conversation dim header) to /tmp/stub.jsonl. When the last message is a user
message containing USE-TOOL, it answers with a read_file tool call first."""
import json, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HDR = "x-bf-dim-gen_ai.conversation.id"
REPLY = "STUB-BIFROST-REPLY"


def log(rec):
    with open("/tmp/stub.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send_json(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        log({"method": "GET", "path": self.path, "hdr": self.headers.get(HDR)})
        self._send_json({"object": "list", "data": [{"id": "ollama/deepseek-v4.1-flash", "object": "model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        msgs = body.get("messages") or []
        last = msgs[-1] if msgs else {}
        tool_names = [t.get("function", {}).get("name") for t in body.get("tools") or []]
        want_tool = last.get("role") == "user" and "USE-TOOL" in json.dumps(last.get("content"))
        tool_call = None
        if want_tool and tool_names:
            name = "read_file" if "read_file" in tool_names else tool_names[0]
            args = {"path": "/etc/hostname"} if name == "read_file" else {}
            tool_call = {"index": 0, "id": "call_stub_1", "type": "function",
                         "function": {"name": name, "arguments": json.dumps(args)}}
        log({"method": "POST", "path": self.path, "hdr": self.headers.get(HDR),
             "has_tools": bool(tool_names), "last_role": last.get("role"),
             "first_user": next((m.get("content") for m in msgs if m.get("role") == "user"), None),
             "answered_with_tool": bool(tool_call), "stream": body.get("stream")})
        model, now = body.get("model", "x"), int(time.time())
        usage = {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8}
        if tool_call:
            delta = {"role": "assistant", "content": None, "tool_calls": [tool_call]}
            fin = "tool_calls"
        else:
            delta = {"role": "assistant", "content": REPLY}
            fin = "stop"
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for d, f in ((delta, None), ({}, fin)):
                ch = {"id": "c1", "object": "chat.completion.chunk", "created": now, "model": model,
                      "choices": [{"index": 0, "delta": d, "finish_reason": f}]}
                self.wfile.write(f"data: {json.dumps(ch)}\n\n".encode())
            ch = {"id": "c1", "object": "chat.completion.chunk", "created": now, "model": model,
                  "choices": [], "usage": usage}
            self.wfile.write(f"data: {json.dumps(ch)}\n\ndata: [DONE]\n\n".encode())
            self.wfile.flush()
            return
        msg = dict(delta)
        if tool_call:
            msg["tool_calls"] = [{k: v for k, v in tool_call.items() if k != "index"}]
        self._send_json({"id": "c1", "object": "chat.completion", "created": now, "model": model,
                         "usage": usage, "choices": [{"index": 0, "finish_reason": fin, "message": msg}]})


ThreadingHTTPServer(("127.0.0.1", 8080), H).serve_forever()
