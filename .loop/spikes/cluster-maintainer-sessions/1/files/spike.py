"""Runs the gateway's own trace expressions on histories with and without `content`."""
import json, re, subprocess, sys, time, uuid
import yaml
source, guard = sys.argv[1], sys.argv[2] == "fixed"
text = re.sub(r"^%\{.*$", "", open(source).read(), flags=re.M)
block = text[text.index("    attributes:\n"):text.index("\nroutes:")]
attributes = yaml.safe_load(block)["attributes"]
asked = attributes["gen_ai.input.messages"]
if guard:
    old = "type(m.content) == list && m.content.exists("
    assert asked.count(old) == 1
    asked = asked.replace(old, "has(m.content) && " + old)
fields = {"asked": asked, "answered": attributes["gen_ai.output.messages"], "session": attributes["gen_ai.conversation.id"], "guardin": attributes["guard.input"]}
config = {"config": {"adminAddr": "off", "logging": {"format": "json"}},
  "gateways": {"default": {"port": 4000}}, "frontendPolicies": {"accessLog": {"add": fields}},
  "llm": {"models": [{"name": "m", "provider": {"custom": {"providerOverride": "ollama", "formats": [{"type": "completions"}]}}, "params": {"baseUrl": "http://127.0.0.1:9001/v1", "apiKey": "x"}}]}}
UP = '''
import json
from http.server import *
class H(BaseHTTPRequestHandler):
    def do_POST(s):
        s.rfile.read(int(s.headers["content-length"]))
        b=json.dumps({"id":"x","object":"chat.completion","created":1,"model":"m","choices":[{"index":0,"message":{"role":"assistant","content":"Green"},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}).encode()
        s.send_response(200); s.send_header("content-type","application/json"); s.send_header("content-length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
ThreadingHTTPServer(("127.0.0.1",9001),H).serve_forever()
'''
def d(*a, i=None): return subprocess.run(["docker", *a], input=i, capture_output=True, text=True, check=True).stdout.strip()
n = "gw-spike-" + uuid.uuid4().hex[:6]
try:
    d("run", "-d", f"--name={n}-up", "python:3.13-alpine", "python", "-c", UP)
    d("create", f"--name={n}", f"--network=container:{n}-up", "cr.agentgateway.dev/agentgateway:v1.8.1", "-f", "/tmp/g.yaml")
    open("g.yaml", "w").write(yaml.safe_dump(config)); d("cp", "g.yaml", f"{n}:/tmp/g.yaml"); d("start", n)
    for case, extra in {"missing": {}, "empty": {"content": ""}, "null": {"content": None}, "parts": {"content": [{"type": "text", "text": "hi"}]}}.items():
        body = {"model": "m", "messages": [{"role": "user", "content": "colour?"}, {"role": "assistant", **extra, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "look", "arguments": "{}"}}]}, {"role": "tool", "tool_call_id": "c1", "content": "green"}]}
        go = f"import urllib.request as u;print(u.urlopen(u.Request('http://127.0.0.1:4000/v1/chat/completions',{json.dumps(body).encode()!r},{{'content-type':'application/json','x-session-id':'{case}'}})).status)"
        for _ in range(20):
            r = subprocess.run(["docker", "exec", f"{n}-up", "python", "-c", go], capture_output=True, text=True)
            if r.returncode == 0: break
            time.sleep(.5)
        else: print(case, r.stderr[-300:])
    time.sleep(1)
    out = subprocess.run(["docker", "logs", n], capture_output=True, text=True); out = out.stdout + out.stderr
    seen = 0
    for line in out.splitlines():
        try: row = json.loads(line)
        except ValueError: continue
        if "session" in row: seen += 1; print(row["session"], "| asked:", str(row.get("asked"))[:230], "| answered:", row.get("answered"))
    if not seen: print(out[-2500:])
finally:
    subprocess.run(["docker", "rm", "-f", n, n + "-up"], capture_output=True)
