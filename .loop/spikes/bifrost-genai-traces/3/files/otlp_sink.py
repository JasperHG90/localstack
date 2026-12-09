"""An OTLP/HTTP trace sink on 127.0.0.1:4320: logs one line per export with its size and the service names it carries."""

import re
from http.server import BaseHTTPRequestHandler, HTTPServer

SVC = re.compile(rb"bf-phase-[a-z]")


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        names = sorted({m.decode() for m in SVC.findall(body)})
        print("EXPORT", self.path, len(body), ",".join(names), flush=True)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-protobuf")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", 4320), H).serve_forever()
