"""Log every inbound HTTP request (method, path, headers, body) and every TLS
ClientHello SNI on 443. Runs inside a python:3-slim container on an internal
docker network; dnsmasq points every name at this container."""
import json, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = "/log/catch.jsonl"
lock = threading.Lock()


def emit(rec):
    rec["t"] = time.strftime("%H:%M:%S")
    with lock, open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")


class H(BaseHTTPRequestHandler):
    def _any(self):
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n) if n else b""
        emit({"kind": "http", "port": self.server.server_port, "method": self.command,
              "path": self.path, "headers": dict(self.headers),
              "body": body.decode("utf-8", "replace")})
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST = do_PUT = do_HEAD = _any

    def log_message(self, *a):
        pass


def sni(data):
    try:
        i = 5 + 4 + 2 + 32
        i += 1 + data[i]
        i += 2 + int.from_bytes(data[i:i + 2], "big")
        i += 1 + data[i]
        end = i + 2 + int.from_bytes(data[i:i + 2], "big")
        i += 2
        while i < end:
            t = int.from_bytes(data[i:i + 2], "big")
            ln = int.from_bytes(data[i + 2:i + 4], "big")
            if t == 0:
                return data[i + 9:i + 4 + ln].decode()
            i += 4 + ln
    except Exception:
        pass
    return None


def tls(port):
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", port))
    s.listen(50)
    while True:
        c, a = s.accept()
        c.settimeout(3)
        try:
            d = c.recv(4096)
            emit({"kind": "tls", "port": port, "sni": sni(d), "peer": a[0]})
        except Exception as e:
            emit({"kind": "tls", "port": port, "err": str(e)})
        c.close()


threading.Thread(target=tls, args=(443,), daemon=True).start()
for p in (80, 8080):
    srv = ThreadingHTTPServer(("0.0.0.0", p), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
emit({"kind": "ready"})
while True:
    time.sleep(3600)
