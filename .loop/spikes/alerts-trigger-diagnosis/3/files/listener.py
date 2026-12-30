"""Fake A2A listener (18080) and fake Telegram (18081) on loopback. One JSON line per request on stdout.

/slow holds its answer for 900 s and logs when the client gives up; /err answers 503.
"""
import http.server, json, select, socket, sys, threading, time

LOCK = threading.Lock()


def out(**k):
    with LOCK:
        sys.stdout.write("HIT " + json.dumps(k) + "\n")
        sys.stdout.flush()


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        t = time.time()
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        out(t=t, port=self.server.server_port, path=self.path, headers=dict(self.headers.items()), body=body,
            peer=self.client_address[0])
        code, answer = 200, {"jsonrpc": "2.0", "id": 1, "result": {"task": {"id": "t", "status": {"state": "TASK_STATE_SUBMITTED"}}}}
        if self.path == "/slow":
            while time.time() - t < 900:
                r, _, _ = select.select([self.connection], [], [], 1)
                if r and not self.connection.recv(1, socket.MSG_PEEK):
                    out(t=time.time(), port=0, path="/slow-gave-up", after=round(time.time() - t, 1))
                    self.close_connection = True
                    return
        if self.path == "/err":
            code, answer = 503, {"error": "invented outage"}
        data = json.dumps(answer).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


for port in (18081, 18080):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=s.serve_forever).start()
