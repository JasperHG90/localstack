import json, subprocess, urllib.error, urllib.request, uuid
T = json.load(open("/spike/tokens.json")); GW = "http://gateway:8090/a2a/hermes"; DIRECT = "http://hermes:9900"
PEER = {"alice": "peer-alice-secret", "bob": "peer-bob-secret"}
def http(url, token, body=None):
    r = urllib.request.Request(url, json.dumps(body).encode() if body else None, {"Content-Type": "application/json", "Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(r, timeout=120) as x: return x.status, x.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def rpc(who, method, params, url=GW):
    s, b = http(url, (T if url.startswith(GW) else PEER)[who], {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    try: return s, json.loads(b)
    except ValueError: return s, b
def ask(who, text, ctx=None, url=GW, **extra):
    s, r = rpc(who, "SendMessage", {"message": {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}], **({"contextId": ctx} if ctx else {})}, **extra}, url)
    t = r.get("result", {}).get("task", {}) if isinstance(r, dict) else {}
    reply = " ".join(p.get("text", "") for a in t.get("artifacts", []) for p in a.get("parts", []))
    return t.get("contextId"), t.get("id"), f"{s} " + (reply or str(r)[:330])
def mem(when):
    stat = dict(l.split() for l in open("/sys/fs/cgroup/memory.stat"))
    ps = subprocess.run("ps ax -o args | grep -c '[g]ateway run'", shell=True, capture_output=True, text=True).stdout.strip()
    print(f"MEMORY {when}: {int(stat['anon']) // 1048576} MiB in use by programs, {ps} gateway processes")
