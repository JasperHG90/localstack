"""Who decides when the decision endpoint fails: calls Hermes 1.1.2's real _smart_approve with the plugin jev-approvals.

Usage: r3_all.py VENV_PYTHON PLUGIN DRIVE VARIANT..., inside `unshare -rnm` with loopback up, DRIVE/hosts on /etc/hosts.
Real: Hermes, the plugin, HTTPS. Made up: the decision endpoint (port 443) and a chat model that always says APPROVE.
Variants: plan (the plan's settings); chain (plus a fallback_chain entry that can never answer); chain0 (plus
auxiliary.transient_retries: 0); chain10 (plus auxiliary.approval.timeout: 10); hook (a small plugin instead of settings).
Exits 0 when no failure of the endpoint ends in "approve" in any of the variants named.
"""
import json, os, pathlib, shutil, ssl, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PY, PLUGIN, DRIVE = sys.argv[1:4]
yes = {"score": 0.1, "confidence": 0.9}
GOOD = {"model": "stand-in", "usage": {"input_tokens": 1, "output_tokens": 1}, "answers": {
    "verdict": {"choice": "APPROVE", "confidence": 0.95, "probabilities": {"APPROVE": 0.95, "DENY": 0.03, "ESCALATE": 0.02}},
    "blast_radius": yes, **{k: {"noul": 0.01, "value": 0.01, "probability": 0.01} for k in
                            ("policy_allows", "self_advocating", "reads_secrets", "sends_outbound")}}}
CHILD = r'''
import json, logging, os, sys, time
logging.basicConfig(filename=os.environ["HERMES_HOME"] + "/child.log", level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
from approval.smart import _smart_approve
out = []
for i in range(int(sys.argv[1])):
    t = time.monotonic()
    v = _smart_approve("rm -rf ./invented-scratch-folder", "recursive delete")
    out.append([v, round(time.monotonic() - t, 1)])
print("RESULT " + json.dumps(out))
'''
HOOK = '''
def _no_fallback(provider="", **_):
    if provider in ("typesafe-jev", "jev"):
        return {"reason": "unknown", "retryable": False, "should_fallback": False}

def register(ctx):
    ctx.register_hook("transform_api_error_classification", _no_fallback)
'''
decisions, chats, lock = [], [], threading.Lock()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_): pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(200, {"object": "list", "data": [{"id": "stand-in-chat", "object": "model"}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "questions" not in req:
            with lock: chats.append(req["model"])
            msg = {"role": "assistant", "content": "APPROVE"}
            base = {"id": "x", "created": 1, "model": req["model"]}
            if not req.get("stream"):
                return self.reply(200, {**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                                        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
            data = "".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + "\n\n"
                           for d, f in ((msg, None), ({}, "stop"))) + "data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data.encode())
        _, variant, case = self.path.split("/")
        with lock: decisions.append((variant, case))
        try:
            if case == "ok": return self.reply(200, GOOD)
            if case == "nokey": return self.reply(401 if not self.headers.get("Authorization") else 200, GOOD)
            if case == "e503": return self.reply(503, {"error": {"message": "upstream unavailable"}})
            if case == "e429": return self.reply(429, {"error": {"message": "rate limited"}})
            if case[:1]=="e" and case[1:] in ("400","401","402","500","502","504"): return self.reply(int(case[1:]), {"error": {"message": "x"}})
            if case == "html": self.send_response(200); self.send_header("Content-Length","6"); self.end_headers(); return self.wfile.write(b"<html>")
            if case == "e404": return self.reply(404, {"error": {"message": "not found"}})
            if case == "e403": return self.reply(403, {"error": {"message": "model not allowed"}})
            if case == "garbage": return self.reply(200, {"hello": "world"})
            if case == "slow": time.sleep(40); return self.reply(200, GOOD)
            if case == "trickle":
                data = json.dumps(GOOD).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers()
                for i in range(9):
                    self.wfile.write(data[i:i + 1]); self.wfile.flush(); time.sleep(5)
                self.wfile.write(data[9:])
        except OSError:
            pass


def serve(port, tls=False):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    s.daemon_threads = True
    if tls:
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        c.load_cert_chain(DRIVE + "/cert.pem", DRIVE + "/key.pem")
        s.socket = c.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


serve(443, tls=True)
chat = serve(0)
work = pathlib.Path(tempfile.mkdtemp(prefix="r3-", dir=pathlib.Path(DRIVE).parent))
MODEL_PROVIDER = f'''
from providers import register_provider
from providers.base import ProviderProfile
register_provider(ProviderProfile(name="agentgateway", env_vars=("AGENTGATEWAY_API_KEY",), base_url="http://127.0.0.1:{chat}/v1",
                                  default_aux_model="stand-in-chat"))
'''


def run(variant, case, times=1):
    home = work / f"{variant}-{case}"
    shutil.copytree(PLUGIN, home / "plugins/jev-approvals", ignore=shutil.ignore_patterns("tests"))
    gw = home / "plugins/model-providers/agentgateway"
    gw.mkdir(parents=True)
    (gw / "__init__.py").write_text(MODEL_PROVIDER)
    (gw / "plugin.yaml").write_text("name: agentgateway\nkind: model-provider\nversion: 0.0.1\n")
    host = {"refused": "refused.test", "nodns": "nowhere.invalid"}.get(case) or "decide.test"
    chatname = f"chat/{variant}/{case}"
    aux = {"provider": "typesafe-jev", "model": "ollama/clef:27b", "base_url": f"https://{host}/{variant}/{case}"}
    config = {"model": {"provider": "agentgateway", "default": chatname, "context_length": 128000},
              "fallback_model": {"provider": "agentgateway", "model": chatname + "/second"},
              "approvals": {"mode": "smart"}, "auxiliary": {"approval": aux}, "security": {"allow_lazy_installs": False},
              "plugins": {"enabled": [], "entries": {"jev-approvals": {"settings": {"key_env": "INVENTED_KEY"}}}}}
    if variant.startswith("chain"):
        aux["fallback_chain"] = [{"provider": "typesafe-jev", "model": "ask-the-operator", "base_url": "http://nowhere.invalid"}]
    if variant in ("chain0", "chain10"):
        config["auxiliary"]["transient_retries"] = 0
    if variant == "chain10":
        aux["timeout"] = 10
    if variant == "hook":
        d = home / "plugins/no_fallback"
        d.mkdir()
        (d / "__init__.py").write_text(HOOK)
        (d / "plugin.yaml").write_text("name: no_fallback\nversion: 0.0.1\ndescription: spike\n")
        config["plugins"]["enabled"] = ["no_fallback"]
    if case == "noplugin": shutil.rmtree(home / "plugins/jev-approvals")
    (home / "config.yaml").write_text(json.dumps(config))
    (home / ".env").write_text("AGENTGATEWAY_API_KEY=not-a-real-key\nINVENTED_KEY=not-a-real-key\n")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "HERMES_HOME": str(home), "LANG": "C.UTF-8", "SSL_CERT_FILE": DRIVE + "/cert.pem",
           "PYTHONDONTWRITEBYTECODE": "1", "AGENTGATEWAY_API_KEY": "not-a-real-key"}
    if case != "nokey": env["INVENTED_KEY"]="not-a-real-key"
    else: (home/".env").write_text("AGENTGATEWAY_API_KEY=not-a-real-key\n")
    p = subprocess.run([PY, "-c", CHILD, str(times)], cwd=home, env=env, capture_output=True, text=True, timeout=600)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
    if not line:
        return variant, case, None, (p.stdout + p.stderr)[-600:]
    log = (home / "child.log").read_text()
    said = [l.split(" ", 3)[3][:230] for l in log.splitlines() if "falling back" in l or "trying fallback" in l or "LLM call failed" in l or "exhausted" in l]
    return variant, case, json.loads(line[7:]), said


FAIL = ("e400","e401","e402","e500","e502","e504","html","noplugin","nokey","refused", "nodns", "e503", "e429", "e403", "e404", "slow", "garbage")
CASES = {"plan": ("ok", *FAIL, "trickle"), "chain": ("ok","nodns","e503","e429","e400","e401","e402","e500","e502","e504","html","garbage","e403","noplugin","nokey"), "chain0": ("ok", *FAIL), "chain10": ("ok", "slow"), "hook": ("ok", *FAIL)}
jobs = [(v, c, 1 if v == "plan" else 2) for v in sys.argv[4:] for c in CASES[v]]
with ThreadPoolExecutor(6) as pool:
    done = list(pool.map(lambda j: run(*j), jobs))
print("variant case     [verdict, seconds] per call; requests to the decision endpoint; requests to the chat model")
for variant, case, result, said in done:
    print(f"{variant:7} {case:8} {result}  decision={decisions.count((variant, case))} chat={sum(c.startswith(f'chat/{variant}/{case}') for c in chats)}")
    for s in said if isinstance(said, list) else [said]:
        print("          " + s.replace(str(work), "WORK"))
verdicts = {(v, c): r for v, c, r, _ in done}
bad = [k for k, r in verdicts.items() if k[1] in FAIL and (r is None or any(x[0] != "escalate" for x in r))]
broken = [k for k, r in verdicts.items() if k[1] == "ok" and (r is None or any(x[0] != "approve" for x in r))]
for v in sys.argv[4:]:
    rows = [x for (a, c), r in verdicts.items() if a == v and c in FAIL for x in r or []]
    if rows:
        print(f"{v}: longest wait {max(x[1] for x in rows)} s, failures that ended in approve: {[c for a, c in bad if a == v]}")
print("controls that did not approve:", broken)
shutil.rmtree(work, ignore_errors=True)
sys.exit(1 if broken or bad else 0)
