"""Hermes's own A2A client, through the llm-token-proxy sidecar, to an agent that wants a token."""
import json, subprocess, sys, time, uuid
import yaml
template, src = sys.argv[1], sys.argv[2]
FAKE = '''
import json
from http.server import *
class H(BaseHTTPRequestHandler):
    def reply(s, code, body):
        b=json.dumps(body).encode(); s.send_response(code); s.send_header("content-type","application/json"); s.send_header("content-length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def go(s):
        n=int(s.headers.get("content-length") or 0); body=json.loads(s.rfile.read(n) or b"{}")
        print(s.command, s.headers["host"], s.path, "token" if s.headers["authorization"]=="Bearer hermes-token" else "NO TOKEN", s.headers.get("a2a-version"), flush=True)
        if s.headers["authorization"]!="Bearer hermes-token": return s.reply(401, {})
        if s.command=="GET": return s.reply(200, {"name":"cluster-diagnostician","description":"d","version":"1","capabilities":{},"skills":[],"defaultInputModes":["text"],"defaultOutputModes":["text"],"supportedInterfaces":[{"protocolBinding":"JSONRPC","protocolVersion":"1.0","url":"http://127.0.0.1:9001/a2a/cluster-diagnostician"}]})
        m=body["params"]["message"]
        s.reply(200, {"jsonrpc":"2.0","id":body["id"],"result":{"task":{"id":"t","contextId":m["contextId"],"status":{"state":"TASK_STATE_COMPLETED"},"artifacts":[{"artifactId":"a","parts":[{"text":"Cause: made up"}]}]}}})
    do_GET=do_POST=go
    def log_message(*a): pass
ThreadingHTTPServer(("127.0.0.1",9001),H).serve_forever()
'''
CALL = '''
import sys, types
sys.path.insert(0, "/src")
# Packages without their __init__, which would pull in all of Hermes.
for name in ("gateway", "gateway.platforms", "hermes_cli", "agent", "plugins", "plugins.platforms", "plugins.platforms.a2a"):
    p=types.ModuleType(name); p.__path__=["/src/"+name.replace(".","/")]; sys.modules[name]=p
m=types.ModuleType("hermes_cli.config"); m.load_config_readonly=lambda: {"a2a_agents":{"diagnostician":{"url":"http://127.0.0.1:8093/a2a/cluster-diagnostician","timeout":570}}}
sys.modules["hermes_cli.config"]=m
from plugins.platforms.a2a import tools
print(tools.a2a_call({"agent":"diagnostician","message":"is anything down?"}))
'''
def d(*a, check=True):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if check and r.returncode: raise SystemExit(r.stderr)
    return r.stdout + r.stderr
def variant(name):
    c = yaml.safe_load(open(template).read().replace("${port}", "8093").replace("${gateway}", "127.0.0.1:9001"))
    [route] = c["routes"]; del route["policies"]["backendTLS"]  # the fake has no TLS
    c["config"]["logging"] = {"format": "json"}
    if name == "a2a policy": route["policies"]["a2a"] = {}
    if name == "a2a policy, own route":
        c["routes"].insert(0, {**json.loads(json.dumps(route)), "matches": [{"path": {"pathPrefix": "/a2a/"}}]}); c["routes"][0]["policies"]["a2a"] = {}
    if name == "no card":
        c["routes"].insert(0, {"matches": [{"path": {"regex": "/a2a/.*/\\.well-known/.*"}}], "policies": {"directResponse": {"status": 404, "body": "{}"}}})
    n = "a2a-spike-" + uuid.uuid4().hex[:6]
    try:
        d("run", "-d", f"--name={n}-f", "-v", f"{src}:/src:ro", "-e", "HERMES_HOME=/tmp/h", "python:3.13-alpine", "python", "-c", FAKE)
        d("create", f"--name={n}", f"--network=container:{n}-f", "cr.agentgateway.dev/agentgateway:v1.8.1", "-f", "/tmp/p.yaml")
        open("p.yaml", "w").write(yaml.safe_dump(c)); open("token", "w").write("hermes-token")
        d("cp", "p.yaml", f"{n}:/tmp/p.yaml"); d("cp", "token", f"{n}:/tmp/token")
        d("cp", "p.yaml", f"{n}:/tmp/p.yaml"); d("start", n); time.sleep(1.5)
        print(f"== {name}"); print(d("exec", f"{n}-f", "python", "-c", CALL, check=False)[-700:].strip())
        print(d("logs", f"{n}-f").strip())
        if "running" not in d("inspect", "-f", "{{.State.Status}}", n): print(d("logs", n)[-600:])
    finally: d("rm", "-f", n, f"{n}-f", check=False)
for v in ["as it is", "a2a policy", "a2a policy, own route", "no card"]: variant(v)
