"""R1: does Claude Code name only the pinned model and send the session header
and bearer on every request? Runs a fake Anthropic endpoint on 127.0.0.1 and
a CONNECT-refusing proxy that counts other hosts. Prints names and counts only."""
import json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CLAUDE = "/home/vscode/.local/bin/claude"
SESSION_H = "x-bf-dim-traceloop.association.properties.session_id"
MODEL = "ollama/glm-5.1"
LOG = []
OTHER_HOSTS = []


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def handle(self):
        try:
            super().handle()
        except ConnectionResetError:
            pass

    def do_CONNECT(self):
        OTHER_HOSTS.append(self.path.split(":")[0])
        self.send_response(403)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def _record(self, body):
        if self.path.startswith("http"):
            OTHER_HOSTS.append(self.path.split("/")[2])
        auth = self.headers.get("Authorization") or ""
        LOG.append({
            "method": self.command,
            "path": self.path.split("?")[0],
            "model": body.get("model") if isinstance(body, dict) else None,
            "stream": bool(body.get("stream")) if isinstance(body, dict) else False,
            "bearer": auth.lower().startswith("bearer "),
            "x_api_key": "x-api-key" in {k.lower() for k in self.headers.keys()},
            "session": self.headers.get(SESSION_H),
        })

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def _wants_tool(body):
        # First main-loop turn (tools offered, no tool_result yet): ask for Bash,
        # which can trigger Claude Code's background small-model checks.
        msgs = body.get("messages") or []
        if not body.get("tools"):
            return False
        for m in msgs:
            c = m.get("content")
            if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                return False
        return True

    def _send_tool(self, model, body):
        tu = {"type": "tool_use", "id": "toolu_1", "name": "Bash",
              "input": {"command": "echo hi && ls", "description": "Print hi"}}
        if not body.get("stream"):
            return self._send(200, {"id": "msg_t", "type": "message", "role": "assistant",
                "model": model, "content": [tu], "stop_reason": "tool_use",
                "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 5}})
        events = [
            ("message_start", {"type": "message_start", "message": {"id": "msg_t", "type": "message",
                "role": "assistant", "model": model, "content": [], "stop_reason": None,
                "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}}),
            ("content_block_start", {"type": "content_block_start", "index": 0,
                "content_block": {"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0,
                "delta": {"type": "input_json_delta", "partial_json": json.dumps(tu["input"])}}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "tool_use",
                "stop_sequence": None}, "usage": {"output_tokens": 5}}),
            ("message_stop", {"type": "message_stop"}),
        ]
        data = "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._record({})
        self._send(404, {"error": "not found"})

    def do_HEAD(self):
        self._record({})
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        body = self._body()
        self._record(body)
        path = self.path.split("?")[0]
        if path.endswith("/v1/messages/count_tokens"):
            return self._send(200, {"input_tokens": 10})
        if not path.endswith("/v1/messages"):
            return self._send(200, {})
        model = body.get("model", "x")
        if self._wants_tool(body):
            return self._send_tool(model, body)
        usage = {"input_tokens": 10, "output_tokens": 2}
        if not body.get("stream"):
            return self._send(200, {
                "id": "msg_1", "type": "message", "role": "assistant", "model": model,
                "content": [{"type": "text", "text": "hi"}],
                "stop_reason": "end_turn", "stop_sequence": None, "usage": usage})
        events = [
            ("message_start", {"type": "message_start", "message": {
                "id": "msg_1", "type": "message", "role": "assistant", "model": model,
                "content": [], "stop_reason": None, "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 1}}}),
            ("content_block_start", {"type": "content_block_start", "index": 0,
                                     "content_block": {"type": "text", "text": ""}}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0,
                                     "delta": {"type": "text_delta", "text": "hi"}}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("message_delta", {"type": "message_delta",
                               "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                               "usage": {"output_tokens": 2}}),
            ("message_stop", {"type": "message_stop"}),
        ]
        data = "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run(port, pins):
    LOG.clear(); OTHER_HOSTS.clear()
    home = tempfile.mkdtemp(prefix="r1home-")
    work = tempfile.mkdtemp(prefix="r1work-")
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": home,
        "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}",
        "ANTHROPIC_AUTH_TOKEN": "dummy-test-token",
        "ANTHROPIC_CUSTOM_HEADERS": f"{SESSION_H}: spike-r1",
        "ANTHROPIC_MODEL": MODEL,
        "HTTPS_PROXY": f"http://127.0.0.1:{port}",
        "HTTP_PROXY": f"http://127.0.0.1:{port}",
        "NO_PROXY": "127.0.0.1,localhost",
    }
    if pins:
        for k in ("ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
                  "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL"):
            env[k] = MODEL
    try:
        p = subprocess.run([CLAUDE, "-p", "say hi", "--max-turns", "3",
                            "--allowedTools", "Bash"], cwd=work, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=90)
        rc, out = p.returncode, (p.stdout.strip()[:80], p.stderr.strip()[:200])
    except subprocess.TimeoutExpired:
        rc, out = "timeout", ("", "")
    msgs = [r for r in LOG if r["method"] == "POST" and "/v1/messages" in r["path"]]
    label = "PINNED" if pins else "UNPINNED"
    print(f"== {label}: claude exit={rc} stdout={out[0]!r} stderr_head={out[1]!r}")
    print(f"   requests to fake endpoint: {len(LOG)}; messages calls: {len(msgs)}")
    for r in LOG:
        print(f"   {r['method']} {r['path']} model={r['model']} stream={r['stream']} "
              f"bearer={r['bearer']} x_api_key={r['x_api_key']} session={r['session']}")
    models = sorted({str(r["model"]) for r in msgs})
    print(f"   models named: {models}")
    hosts = {}
    for h in OTHER_HOSTS:
        hosts[h] = hosts.get(h, 0) + 1
    print(f"   other-host attempts via proxy: {sum(hosts.values())} {hosts}")
    ok = (rc == 0 and len(msgs) > 0 and models == [MODEL]
          and all(r["session"] == "spike-r1" and r["bearer"] for r in LOG))
    return ok


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    print("claude version:", subprocess.run([CLAUDE, "--version"], capture_output=True,
                                             text=True).stdout.strip())
    pinned_ok = run(port, True)
    unpinned_ok = run(port, False)
    print(f"RESULT pinned_clean={pinned_ok} unpinned_clean={unpinned_ok}")
    sys.exit(0 if pinned_ok else 1)


main()
