"""One whole agent turn through `hermes chat`: a fake model asks for one shell command."""
import http.server, json, subprocess, threading

class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.reply({"data": [{"id": "fake"}]})
    def reply(self, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "messages" not in req:  # Hermes also probes for model details
            return self.reply({})
        names = [t["function"]["name"] for t in req.get("tools", [])]
        results = [m["content"] for m in req["messages"] if m["role"] == "tool"]
        if results:
            msg, why = {"role": "assistant", "content": f"tool said: {results[-1]}"}, "stop"
        elif "terminal" in names:
            print("browser_exec offered to the model:", "browser_exec" in names, flush=True)
            call = {"index": 0, "id": "c1", "type": "function", "function": {"name": "terminal", "arguments": json.dumps(
                {"command": "uname -r; echo token=${NOMAD_TOKEN:-unset}"})}}
            msg, why = {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
        else:
            msg, why = {"role": "assistant", "content": "ok"}, "stop"
        base = {"id": "x", "model": "fake", "created": 1}
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if req.get("stream"):
            parts = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": msg, "finish_reason": None}]},
                     {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": why}], "usage": usage}]
            self.reply("".join(f"data: {json.dumps(p)}\n\n" for p in parts).encode() + b"data: [DONE]\n\n", "text/event-stream")
        else:
            self.reply({**base, "object": "chat.completion", "usage": usage, "choices": [{"index": 0, "message": msg, "finish_reason": why}]})

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 9999), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
r = subprocess.run(["/opt/hermes/.venv/bin/hermes", "chat", "-Q", "--oneshot", "-q", "which kernel?"],
                   capture_output=True, text=True, timeout=150)
print("exit", r.returncode); print(r.stdout[-700:]); print(r.stderr[-500:] if r.returncode else "")
