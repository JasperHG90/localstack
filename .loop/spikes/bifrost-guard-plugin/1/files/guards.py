"""Pattern guards on the real agentgateway image, with the lab's retry, eviction and two-key setup.
Every key, card and IBAN below is invented."""
import json, re, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
IMAGE, NET = "cr.agentgateway.dev/agentgateway:v1.8.1", "agwguard"
def sh(*a, check=True): return subprocess.run(a, capture_output=True, text=True, check=check).stdout
R = "Aa0Bb1Cc2Dd3Ee4Ff5Gg6Hh7Ii8Jj9Kk0Ll1"
KIND = "PRIVATE " + "KEY-----"
PEM = "-----BEGIN " + KIND + "\n" + "\n".join([R + R[:28]] * 4) + "\n-----END " + KIND
FAKE = {"private_key": PEM, "vault": "hvs." + R, "github": "ghp_" + R, "aws": "AKIA" + "ABCDEFGH234567AB", "google": "AIza" + R[:35],
        "llm": "sk-ant-" + R, "slack": "xoxb-1234567890-" + R[:12], "tailscale": "tskey-auth-" + R[:20], "telegram": "123456789:AA" + R[:33],
        "jwt": "eyJ" + R[:20] + ".eyJ" + R[:20] + "." + R, "iban_nl": "NL91 ABNA 0417 1643 00", "bsn_labeled": "BSN: 123456782"}
RULES = {"private_key": r"-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----[\s\S]{64,}?-----END[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----",
 "vault": r"\bhv[sbr]\.[A-Za-z0-9_-]{24,}", "github": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{82})", "aws": r"\b(?:AKIA|ASIA)[A-Z2-7]{16}\b",
 "google": r"\bAIza[A-Za-z0-9_-]{35}", "llm": r"\bsk-(?:ant|proj|svcacct|admin|or)-[A-Za-z0-9_-]{20,}", "slack": r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}",
 "tailscale": r"\btskey-[a-z]+-[A-Za-z0-9-]{10,}", "telegram": r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{33}\b", "jwt": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
 "iban_nl": r"\bNL[0-9]{2} ?[A-Z]{4} ?[0-9]{4} ?[0-9]{4} ?[0-9]{2}\b",
 "bsn_labeled": r"(?i)\b(?:bsn|burgerservicenummer)\b[^0-9\n]{0,20}[0-9]{9}\b"}
SCOPE = ["systemPrompt", "messages", "toolOutput", "toolInput"]
EVICT = {"unhealthyExpression": "response.code in [401, 403, 429] || response.code >= 500", "eviction": {"duration": "30s", "consecutiveFailures": 1, "restoreHealth": 1.0}}
def guard(action, rules, scope=SCOPE, **kw): return {"scope": scope, "regex": {"action": action, "rules": rules}, **kw}
def config(guards):
    def model(name, n, internal=True):
        m = {"name": name, "provider": {"custom": {"providerOverride": "ollama", "formats": [{"type": t} for t in ("completions", "messages", "responses", "embeddings")]}},
             "params": {"baseUrl": "http://upstream:9001/v1", "apiKey": f"key-{n}", "model": "m"}}
        return m | ({"visibility": "internal", "health": EVICT} if internal else {})
    return {"config": {"adminAddr": "off", "statsAddr": "0.0.0.0:8091", "readinessAddr": "0.0.0.0:8092"}, "gateways": {"default": {"port": 8090}},
        "frontendPolicies": {"http": {"maxBufferSize": 33554432}, "accessLog": {"add": {"guards": "toJson(default(guardrails, []))"}},
            "tracing": {"host": "upstream:9001", "protocol": "http", "randomSampling": "true", "attributes": {"gateway.masked": "default(guardrails, []).exists(g, g.action == \"mask\") ? \"marked-yes\" : \"marked-no\"", "gen_ai.input.messages": "toJson(json(request.body).messages)"}}},
        "llm": {"policies": {"guardrails": guards, "timeout": {"backendRequestTimeout": "120s"}, "retry": {"attempts": 2, "backoff": "500ms", "codes": [401, 403, 429, 500, 502, 503, 504]}},
            "models": [model("ollama-1/m", 1), model("ollama-2/m", 2), model("embark/m", 3, False)],
            "virtualModels": [{"name": "ollama/m", "routing": {"failover": {"targets": [{"model": "ollama-1/m", "priority": 0}, {"model": "ollama-2/m", "priority": 0}]}}}]}}
def call(method, port, path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode() if body else None, {"content-type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def ports(name, *inner): return [int(sh("docker", "port", name, str(p)).split()[0].rsplit(":", 1)[1]) for p in inner]
def clean(): sh("sh", "-c", "docker ps -aq --filter name=^agwguard- | xargs -r docker rm -fv; docker network rm agwguard", check=False)
def gateway(guards):
    sh("docker", "rm", "-fv", "agwguard-gw", check=False)
    sh("docker", "create", "--name", "agwguard-gw", "--network", NET, "-e", "OTEL_BSP_SCHEDULE_DELAY=200", "-p", "127.0.0.1::8090", "-p", "127.0.0.1::8091", "-p", "127.0.0.1::8092", IMAGE, "-f", "/gw.json")
    (HERE / "gw.json").write_text(json.dumps(config(guards)))
    sh("docker", "cp", str(HERE / "gw.json"), "agwguard-gw:/gw.json"); sh("docker", "start", "agwguard-gw")
    api, stats, ready = ports("agwguard-gw", 8090, 8091, 8092)
    for _ in range(60):
        try:
            if call("GET", ready, "/healthz/ready")[0] == 200: return api, stats
        except OSError: pass
        time.sleep(0.5)
    sys.exit(subprocess.run(["docker", "logs", "--tail", "20", "agwguard-gw"], capture_output=True, text=True).__str__())
def metrics(stats): return [l for l in call("GET", stats, "/metrics")[1].splitlines() if l.startswith("agentgateway_guardrail_checks_total")]
def main():
    clean(); sh("docker", "network", "create", NET)
    sh("docker", "create", "--name", "agwguard-up", "--network", NET, "--network-alias", "upstream", "-p", "127.0.0.1::9001", "python:3.13-slim", "python", "-u", "/u.py")
    sh("docker", "cp", str(HERE / "upstream.py"), "agwguard-up:/u.py"); sh("docker", "start", "agwguard-up"); time.sleep(2)
    up, = ports("agwguard-up", 9001)
    sent = lambda: json.loads(call("GET", up, "/log")[1])
    spans = lambda: "".join(json.loads(call("GET", up, "/spans")[1]))
    secret, every = FAKE["vault"], [{"pattern": p} for p in RULES.values()]
    chat = lambda text, **kw: {"model": "ollama/m", "messages": [{"role": "user", "content": text}], **kw}

    print("== every rule masks its invented value, and no other rule is needed")
    api, stats = gateway({"request": [guard("mask", every)]})
    for name, value in FAKE.items():
        call("POST", api, "/v1/chat/completions", chat(f"before {value} after"))
        print(f"  {name:12} provider got {json.loads(sent()[-1]['body'])['messages'][0]['content']!r}")

    args = json.dumps({"command": f"curl -H 'X-Vault-Token: {secret}' x", "key": PEM})
    print("== mask, per API and place in the request")
    reqs = {
      "/v1/chat/completions": {"model": "ollama/m", "messages": [{"role": "system", "content": "SYS " + secret}, {"role": "user", "content": [{"type": "text", "text": "USR " + secret}]},
          {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "sh", "arguments": args}}]}, {"role": "tool", "tool_call_id": "1", "content": "OUT " + secret}]},
      "/v1/messages": {"model": "ollama/m", "max_tokens": 9, "system": "SYS " + secret, "messages": [{"role": "user", "content": "USR " + secret},
          {"role": "assistant", "content": [{"type": "thinking", "thinking": "THK " + secret, "signature": "c2ln"}, {"type": "tool_use", "id": "1", "name": "sh", "input": json.loads(args)}]},
          {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": [{"type": "text", "text": "OUT " + secret}]}]}]},
      "/v1/responses": {"model": "ollama/m", "instructions": "SYS " + secret, "input": [{"role": "user", "content": "USR " + secret},
          {"type": "function_call", "call_id": "1", "name": "sh", "arguments": args}, {"type": "function_call_output", "call_id": "1", "output": "OUT " + secret}]}}
    for path, body in reqs.items():
        for stream in (False, True):
            if stream and path != "/v1/chat/completions": continue
            status, _ = call("POST", api, path, body | {"stream": stream}); got = sent()[-1]; text = got["body"]
            left = [w for w in ("SYS", "USR", "THK", "OUT", "X-Vault-Token:") if f"{w} {secret}" in text]
            found = re.search(r'"arguments":("(?:[^"\\]|\\.)*")', text)
            valid = json.loads(json.loads(found[1])) and "still JSON" if found else "an object"
            print(f"  {path} stream={stream}: {status}, provider path {got['path']}, secrets left at {left or 'none'}, private key left {'BEGIN PRIVATE' in text}, tool arguments {valid}")
    b = {"model": "embark/m", "input": "EMB " + secret}; s, _ = call("POST", api, "/v1/embeddings", b)
    print(f"  /v1/embeddings: {s}, secret reached the provider {secret in sent()[-1]['body']}")

    print("== does the trace hold the raw prompt?"); spans(); call("POST", api, "/v1/chat/completions", chat("TRACEME " + secret)); time.sleep(2); t = spans()
    print(f"  provider got the secret {secret in sent()[-1]['body']}, span has TRACEME {'TRACEME' in t}, span has the secret {secret in t}, span has <masked> {'<masked>' in t}, gateway.masked says yes {'marked-yes' in t}"); print("   ", metrics(stats))

    print("== default scope, without toolInput")
    api, stats = gateway({"request": [{"regex": {"action": "mask", "rules": every}}]})
    call("POST", api, "/v1/chat/completions", reqs["/v1/chat/completions"]); print(f"  secret left in tool arguments {'X-Vault-Token: ' + secret in sent()[-1]['body']}")

    print("== reject, 403 against 400, with the lab's retry and eviction")
    for code in (403, 400):
        api, stats = gateway({"request": [guard("reject", every, rejection={"status": code, "body": "refused"})]})
        t0 = time.time(); s, _ = call("POST", api, "/v1/chat/completions", chat(secret)); took = time.time() - t0; refused = len(sent())
        ok = [call("POST", api, "/v1/chat/completions", chat("hello"))[0] for _ in range(20)]; keys = [x["key"][-5:] for x in sent()]
        print(f"  {code}: answer {s} in {took:.1f}s, provider calls {refused}, then 20 clean calls: {({c: ok.count(c) for c in set(ok)})}, per key {({k: keys.count(k) for k in sorted(set(keys))})}")
        print("   ", metrics(stats))

    print("== audit, one guard per rule: what shows which rule hit")
    api, stats = gateway({"request": [guard("audit", [{"pattern": p}]) for p in RULES.values()]}); spans()
    s, _ = call("POST", api, "/v1/chat/completions", chat("x " + FAKE["github"])); time.sleep(1)
    logs = subprocess.run(["docker", "logs", "agwguard-gw"], capture_output=True, text=True); line = [l for l in (logs.stdout + logs.stderr).splitlines() if "guards=" in l or '"guards"' in l][-1]
    print(f"  {s}, provider got it unmasked {FAKE['github'] in sent()[-1]['body']}"); print("  log:", line[line.index("guards"):][:1400]); print("   ", metrics(stats))

    print("== built-in card rule on microsecond timestamps")
    api, stats = gateway({"request": [guard("mask", [{"builtin": "creditCard"}])]})
    stamps = [str(1797421210000000 + i * 7919) for i in range(1000)]
    call("POST", api, "/v1/chat/completions", chat("\n".join(stamps))); got = json.loads(sent()[-1]["body"])["messages"][0]["content"]
    print(f"  {got.count('<CREDIT_CARD>')} of 1000 replaced")

    print("== added time and memory, this machine")
    line = "2026-12-17T08:00:00Z radxa agentgateway[1]: GET /v1/models 200 path=/alloc/data/models.json id=3f9a77c1-5b1e-4f3c\n"
    for label, g in (("none", None), ("12 rules, mask", {"request": [guard("mask", every)]}), ("12 guards, audit", {"request": [guard("audit", [{"pattern": p}]) for p in RULES.values()]})):
        api, stats = gateway(g)
        for size in (100_000, 3_000_000):
            body = chat(line * (size // len(line))); call("POST", api, "/v1/chat/completions", body); ts = []
            for _ in range(15): t0 = time.time(); call("POST", api, "/v1/chat/completions", body); ts.append(time.time() - t0)
            sent(); spans(); print(f"  {label:17} {size:>9} bytes: median {sorted(ts)[7]*1000:.0f} ms")
        print("   memory", sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", "agwguard-gw").strip())
try: main()
finally: clean()
