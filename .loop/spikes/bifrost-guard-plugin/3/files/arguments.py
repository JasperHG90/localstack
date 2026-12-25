"""Do the corrected patterns keep tool arguments valid JSON on the real agentgateway image?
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
RULES = {"private_key": r"-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----[^\x22]{64,}?-----END[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----",
 "vault": r"\bhv[sbr]\.[A-Za-z0-9_-]{24,}", "github": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{82})", "aws": r"\b(?:AKIA|ASIA)[A-Z2-7]{16}\b",
 "google": r"\bAIza[A-Za-z0-9_-]{35}", "llm": r"\bsk-(?:ant|proj|svcacct|admin|or)-[A-Za-z0-9_-]{20,}", "slack": r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}",
 "tailscale": r"\btskey-[a-z]+-[A-Za-z0-9-]{10,}", "telegram": r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{33}\b", "jwt": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
 "iban_nl": r"\bNL[0-9]{2} ?[A-Z]{4} ?[0-9]{4} ?[0-9]{4} ?[0-9]{2}\b",
 "bsn_labeled": r"(?i)\b(?:bsn|burgerservicenummer)\b[^0-9\n\x22\\]{0,20}[0-9]{9}\b"}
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

    print("== tool arguments with each value as a string, in text, as a number, nested, and a key cut off in one field")
    cases = [{"bsn": "123456782"}, {"bsn": 123456782, "x": 1}, {"note": "BSN: 123456782"}, {"raw": json.dumps({"bsn": "123456782"})}, {"a": PEM[:200], "b": PEM[200:]}] + [{"v": v, "t": f"x {v} y"} for v in FAKE.values()]
    for path in ("/v1/chat/completions", "/v1/responses"):
        bad, left = [], []
        for case in cases:
            a = json.dumps(case)
            body = {"model": "ollama/m", "messages": [{"role": "user", "content": "x"}, {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "f", "arguments": a}}]}, {"role": "tool", "tool_call_id": "1", "content": "ok"}]} if "chat" in path else {"model": "ollama/m", "input": [{"role": "user", "content": "x"}, {"type": "function_call", "call_id": "1", "name": "f", "arguments": a}, {"type": "function_call_output", "call_id": "1", "output": "ok"}]}
            call("POST", api, path, body); got = json.loads(sent()[-1]["body"])
            out = got["messages"][1]["tool_calls"][0]["function"]["arguments"] if "chat" in path else got["input"][1]["arguments"]
            try: json.loads(out)
            except ValueError: bad.append(list(case))
            if out == a: left.append(a[:45])
        print(f"  {path}: {len(cases)} arguments, broken JSON {bad or 'none'}, passed unmasked {left}")

if __name__ == "__main__":
    try: main()
    finally: clean()
