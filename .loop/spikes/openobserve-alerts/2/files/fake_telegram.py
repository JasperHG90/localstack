"""Fake Telegram Bot API: logs each POST body to stdout as one JSON line, answers like sendMessage."""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        print(json.dumps({"path": self.path, "ctype": self.headers.get("Content-Type"), "body": raw}), flush=True)
        ok = self.path.startswith("/bot") and self.path.endswith("/sendMessage")
        try:
            json.loads(raw)
        except ValueError:
            ok = False
        out = {"ok": True, "result": {"message_id": 1, "chat": {"id": -1001}, "text": "x"}} if ok else \
            {"ok": False, "error_code": 400, "description": "Bad Request: can't parse JSON"}
        b = json.dumps(out).encode()
        self.send_response(200 if ok else 400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


HTTPServer(("0.0.0.0", int(sys.argv[1]) if len(sys.argv) > 1 else 8081), H).serve_forever()
