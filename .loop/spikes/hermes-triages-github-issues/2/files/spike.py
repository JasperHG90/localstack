"""Does `tailscale funnel --set-path` publish one path to a gateway on another host, and nothing else?

Runs tailscale's own CLI and Funnel ingress code, at two release tags, in front of the lab's
agentgateway version. Joins no tailnet and publishes nothing. Exits 0 only if the risk does not hold.
The target "*" on v1.94.2 is printed as HAZARD and not judged: it hangs tailscaled, but opens no path.
Needs, beside its folder: src194/ and src/ (tailscale at v1.94.2 and v1.106.6) and agw/agentgateway.
Needs in BUILD: go125/ and go/ (Go 1.25.5 and 1.27.4).
"""
import http.server, json, os, posixpath, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = Path.home() / ".cache/spike-r1-build"  # /tmp is a small tmpfs
MOUNT = "/webhooks/github-triage"
BODY = rb'{"a": 1,  "b":"\u00e9"}'


def stub(name):
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            same = body == BODY and self.headers.get("x-hub-signature-256") == "sha256=abc"
            out = f"{name} path={self.path} host={self.headers['host']} signed_body_intact={same}".encode()
            self.send_response(200)
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a): pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


def free_port():
    with socket.socket() as s:
        s.bind(("", 0))
        return s.getsockname()[1]


with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.connect(("192.0.2.1", 9))  # no packet is sent, this only picks the outgoing address
    ip = s.getsockname()[0]
assert not ip.startswith("127."), ip
port = free_port()
out = Path(tempfile.mkdtemp())
cfg = {
    "config": {"adminAddr": "off", "statsAddr": f"127.0.0.1:{free_port()}", "readinessAddr": f"127.0.0.1:{free_port()}"},
    "gateways": {"default": {"port": port}},
    "routes": [
        {"name": "triage", "gateways": "default", "matches": [{"path": {"exact": MOUNT}}],
         "policies": {"authorization": {"rules": [{"require": 'request.method == "POST"'}]}},
         "backends": [{"host": f"127.0.0.1:{stub('HERMES')}"}]},
        {"name": "rest", "gateways": "default", "matches": [{"path": {"pathPrefix": "/"}}],
         "backends": [{"host": f"127.0.0.1:{stub('OTHER-ROUTE')}"}]},
    ],
}
(out / "gw.json").write_text(json.dumps(cfg))
gwlog = open(out / "gw.log", "w")
gw = subprocess.Popen([ROOT / "agw/agentgateway", "-f", out / "gw.json"], stdout=gwlog, stderr=gwlog)
bad = []
try:
    for _ in range(100):
        try:
            socket.create_connection((ip, port), 1).close()
            break
        except OSError:
            time.sleep(0.2)
    else:
        sys.exit("gateway did not start:\n" + (out / "gw.log").read_text()[-3000:])
    print("gateway is agentgateway 1.8.1 on a non-loopback address")
    env = os.environ | {"SPIKE_GW": f"{ip}:{port}", "SPIKE_OUT": str(out), "GOTOOLCHAIN": "local", "GOFLAGS": "-mod=mod",
                        "GOPATH": str(BUILD / "gopath"), "GOCACHE": str(BUILD / "gocache"), "GOTMPDIR": str(BUILD / "tmp")}
    for tag, src, go, cert in (("v1.94.2", "src194", "go125", "cert_old_test.go"), ("v1.106.6", "src", "go", "cert_new_test.go")):
        src = ROOT / src
        shutil.copy(HERE / "spike_cli_test.go", src / "cmd/tailscale/cli/spike_cli_test.go")
        shutil.copy(HERE / "spike_ingress_test.go", src / "ipn/ipnlocal/spike_ingress_test.go")
        shutil.copy(HERE / cert, src / "ipn/ipnlocal/spike_cert_test.go")
        text = ""
        for pkg, test in (("./cmd/tailscale/cli", "TestSpikeFunnelCLI"), ("./ipn/ipnlocal", "TestSpikeFunnelIngress")):
            r = subprocess.run([BUILD / go / "go/bin/go", "test", "-count=1", "-v", "-run", f"^{test}$", pkg], cwd=src, env=env, capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"{tag} {test} failed\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
            text += r.stdout
        print(f"\n== tailscale {tag}")
        rows = 0
        for line in text.splitlines():
            if "CONFIG" in line:
                print(line.split(": ", 1)[1].replace(ip, "LAN-IP"))
            if "RESULT\t" not in line:
                continue
            rows += 1
            _, mode, uri, status, body = line.split("RESULT", 1)[1].split("\t")
            print(f"{mode:8} {uri:55} {status} {body}")
            path = urllib.parse.unquote(uri.removeprefix("http://evil.example").split("?")[0])
            clean = posixpath.normpath(path)
            inside = clean == MOUNT or clean.startswith(MOUNT + "/")
            if mode == "target":
                ok = status == "RST"
            elif mode == "cpu":
                ok = tag == "v1.94.2" or float(status) < 0.5
            elif uri == "*" and tag == "v1.94.2":
                print("HAZARD   the request above never returned")
                continue
            elif mode == "stripped":
                continue  # shown for the plan, not the setup under test
            elif uri.split("?")[0] == MOUNT:
                ok = body.startswith("HERMES") and "signed_body_intact=True" in body
            elif body.startswith(("HERMES", "OTHER-ROUTE")):
                seen = posixpath.normpath(urllib.parse.unquote(body.split("path=")[1].split(" ")[0].split("?")[0]))
                ok = inside and (seen == MOUNT or seen.startswith(MOUNT + "/"))
                ok = ok and (not body.startswith("HERMES") or seen == MOUNT)
            else:
                ok = status[0] == "4"
            if not ok:
                bad.append((tag, mode, uri, status, body))
        assert rows == 53, rows
finally:
    gw.terminate()
print("\nVIOLATIONS", bad)
sys.exit(1 if bad else 0)
