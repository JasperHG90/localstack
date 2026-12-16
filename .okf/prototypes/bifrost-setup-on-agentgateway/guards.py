"""Built-in guards (reject, mask, with and without streaming on) and what the metrics say about a dead provider key."""
import os
from lib import *

B, K = G["agentgateway"]
CFG, AUTH = "work/cfg/agentgateway.yaml", {"authorization": "Bearer " + K["guards"]}
CARD = "My card is 4111 1111 1111 1111, thanks."

def guarded(name, request, response, streaming="Disabled"):
    return f"""  - name: guard/{name}
    provider: gemini
    params: {{apiKey: $GEMINI_API_KEY, baseUrl: "http://upstream:9002"}}
    transformation: {{model: '"gemini-flash-latest"'}}
    guardrails:
      streaming: {streaming}
      request: [{{regex: {{action: {request}, rules: [{{builtin: creditCard}}]}}}}]
      response: [{{regex: {{action: {response}, rules: [{{pattern: "gemini says"}}]}}}}]
"""

def pair(code):
    """Two healthy keys for one model. Only the first one's replies are refused, with this status code."""
    one = lambda n, guard: f"""  - name: pair{code}-{n}/*
    visibility: internal
    provider: gemini
    params: {{apiKey: up-{n}, baseUrl: "http://upstream:9002"}}
    transformation: {{model: '"gemini-flash-latest"'}}
    health: {{unhealthyExpression: 'response.code in [401, 403, 429] || response.code >= 500', eviction: {{duration: 30s, consecutiveFailures: 1, restoreHealth: 1.0}}}}
{guard}"""
    refuse = f"""    guardrails: {{response: [{{regex: {{action: reject, rules: [{{pattern: "gemini says"}}]}}, rejection: {{status: {code}, body: "refused"}}}}]}}
"""
    return one("a", refuse) + one("b", "")

def pair_name(code): return f"""  - {{name: guard/pair{code}, routing: {{failover: {{targets: [{{model: pair{code}-a/x, priority: 0}}, {{model: pair{code}-b/x, priority: 0}}]}}}}}}
"""

text = open(CFG).read()
new = text.replace("  models:\n", "  models:\n" + guarded("reject", "reject", "reject") + guarded("mask", "mask", "mask")
    + guarded("reject-streams", "reject", "reject", "Enabled") + guarded("mask-streams", "mask", "mask", "Enabled") + pair(403) + pair(400), 1)
new = new.replace("  virtualModels:\n", "  virtualModels:\n" + pair_name(403) + pair_name(400), 1)
new = new.replace("      - {key: $VK_CLAUDE,", '      - {key: sk-local-guards, metadata: {name: guards}, allowedModels: ["guard/*"]}\n      - {key: $VK_CLAUDE,')
def put(t): open("work/cfg/tmp.yaml", "w").write(t); os.rename("work/cfg/tmp.yaml", CFG); time.sleep(3)

put(new)
for model in ("guard/reject", "guard/mask", "guard/reject-streams", "guard/mask-streams"):
    for what, prompt in (("card in the prompt", CARD), ("clean prompt, matching reply", "hi")):
        for stream in (False, True):
            reset()
            s, b = http("POST", B + "/v1/chat/completions", {"model": model, "stream": stream, "messages": [{"role": "user", "content": prompt}]}, AUTH)
            sent = json.dumps([x["body"] for x in log()])
            print(f"{model} | {what} | stream={stream} | {s} | provider calls: {len(log())}, saw the card: {'4111' in sent} | reply has the matched text: {b'gemini says' in b} | {b[:110]!r}")
for code in (403, 400):
    reset()
    codes = collections.Counter(http("POST", B + "/v1/chat/completions", chat(f"guard/pair{code}"), AUTH)[0] for _ in range(30))
    print(f"two keys, the first one's replies refused with {code}, 30 calls: {dict(codes)}, provider calls per key {dict(collections.Counter(x['key'] for x in log()))}")
put(text)

reset(fail_key="up-ollama-second", status=429)
for _ in range(20): http("POST", B + "/v1/chat/completions", chat("ollama/gemma4:31b", max_tokens=3), {"authorization": "Bearer " + K["hermes"]})
lines = [l for l in http("GET", "http://localhost:25020/metrics")[1].decode().splitlines() if not l.startswith("#")]
print("\nmetric names:", sorted({l.split("{")[0].split(" ")[0] for l in lines if "cgroup" not in l and "process_" not in l and "tokio" not in l and "_bucket" not in l}))
print("series that name one of the two Ollama keys' entries:", [l[:260] for l in lines if "ollama-second" in l or "ollama-personal" in l][:6])
print("series with a 429:", [l[:330] for l in lines if 'status="429"' in l][:6])
print("retries:", [l[:260] for l in lines if l.startswith("agentgateway_retries")][:4])
