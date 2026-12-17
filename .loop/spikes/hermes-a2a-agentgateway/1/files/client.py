import json, sys, urllib.error, urllib.request, uuid
T = json.load(open("/spike/tokens.json")); GW = "http://gateway:8090/a2a/hermes"
def http(url, token=None, body=None, **headers):
    h = {"Content-Type": "application/json", **{k.replace("_", "-"): v for k, v in headers.items()}}
    if token: h["Authorization"] = "Bearer " + token
    r = urllib.request.Request(url, json.dumps(body).encode() if body else None, h)
    try:
        with urllib.request.urlopen(r, timeout=120) as x: return x.status, x.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def rpc(who, method, params, **h):
    s, b = http(GW, T.get(who, who), {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, A2A_Version="1.0", **h)
    try: return s, json.loads(b)
    except ValueError: return s, b
def msg(text, ctx=None):
    return {"message": {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}], **({"contextId": ctx} if ctx else {})}}
def ask(who, text, ctx=None, **h):
    s, r = rpc(who, "SendMessage", msg(text, ctx), **h)
    t = r.get("result", {}).get("task", {}) if isinstance(r, dict) else {}
    reply = " ".join(p.get("text", "") for a in t.get("artifacts", []) for p in a.get("parts", []))
    return s, t.get("contextId"), t.get("id"), t.get("status", {}).get("state"), reply or str(r)[:200]
print("== agent card")
s, b = http(GW + "/.well-known/agent-card.json", T["alice"]); c = json.loads(b) if s == 200 else b
print(s, c["supportedInterfaces"], "top-level url:", c["url"], "skills:", len(c["skills"])) if s == 200 else print(s, b)
s, b = http(GW + "/.well-known/agent-card.json", T["alice"], Host="agentgateway.example", X_Forwarded_Proto="https"); print("behind TLS proxy:", s, json.loads(b)["supportedInterfaces"][0]["url"] if s == 200 else b)
print("no token:", http(GW + "/.well-known/agent-card.json")[0])
print("== who gets in")
a = ask("alice", "WORD-ALICE1"); print("alice:", a)
b = ask("bob", "WORD-BOB1"); print("bob:", b)
for who in ("carol", "wrong-aud", "expired", "peer-alice-secret"): print(who, "->", ask(who, "WORD-X")[0])
print("no token ->", http(GW, None, {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": msg("WORD-X")})[0])
print("gateway's Hermes token used straight on the model API ->", http("http://gateway:8090/v1/chat/completions", T["alice"], {"model": "fake", "messages": []})[0])
print("model API still works ->", http("http://gateway:8090/v1/chat/completions", "llm-key", {"model": "fake", "messages": [{"role": "user", "content": "WORD-LLM"}]})[0])
print("== streaming"); s, b = http(GW, T["alice"], {"jsonrpc": "2.0", "id": 1, "method": "SendStreamingMessage", "params": msg("WORD-S")}); print(s, [l[:150] for l in b.splitlines() if l.startswith("data")][-3:])
print("== same caller, same conversation:", ask("alice", "WORD-ALICE2", a[1])[4])
print("== are callers kept apart?")
def listing(body): s, r = http(GW, T["bob"], body); return s, (a[2] in r)
L = {"jsonrpc": "2.0", "id": 1, "params": {"includeArtifacts": True}}
print("bob lists tasks, alice's among them:", listing({**L, "method": "ListTasks"}), "old name:", listing({**L, "method": "tasks/list"}))
raw = urllib.request.Request(GW, b'{"jsonrpc":"2.0","id":1,"method":"GetTask","method":"ListTasks","params":{}}', {"Content-Type": "application/json", "Authorization": "Bearer " + T["bob"]})
raw2 = urllib.request.Request(GW, b'{"jsonrpc":"2.0","id":1,"method":"ListTasks","method":"GetTask","params":{}}', {"Content-Type": "application/json", "Authorization": "Bearer " + T["bob"]})
for name, r in (("duplicate method, list last", raw), ("duplicate method, list first", raw2)):
    try:
        with urllib.request.urlopen(r, timeout=60) as x: t = x.read().decode(); print(name + ":", x.status, "leaks" if a[2] in t else t[:90])
    except urllib.error.HTTPError as e: print(name + ":", e.code)
print("metrics page:", http(GW + "/metrics", T["bob"])[0], "root page:", http(GW + "/", T["bob"])[0])
print("bob, if he knew alice's ids: continue ->", ask("bob", "WORD-BOB2", a[1])[4][:60], "| read ->", "result" in rpc("bob", "GetTask", {"id": a[2]})[1])
print("bob, with a made-up id: read ->", "result" in rpc("bob", "GetTask", {"id": "task-0000000000000000"})[1])
print("alice reads her own task:", "result" in rpc("alice", "GetTask", {"id": a[2]})[1])
print("== tools offered"); print(ask("alice", "WORD-TOOLS")[4])
