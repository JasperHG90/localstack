"""Agentgateway only: budgets, config reload and the admin port."""
import os, subprocess
from lib import *

B, K = G["agentgateway"]
CFG = "work/cfg/agentgateway.yaml"
def au(k): return {"authorization": "Bearer " + k}
def embed(k): return http("POST", B + "/v1/embeddings", {"model": "embark/embedding", "input": "a"}, au(k))[0]
def many(n): return dict(collections.Counter(http("POST", B + "/v1/chat/completions", chat("ollama/gemma4:31b", max_tokens=3), au(K["hermes"]))[0] for _ in range(n)))
def put(text):
    """Replace the file by rename, the way a Nomad template does."""
    open("work/cfg/tmp.yaml", "w").write(text); os.rename("work/cfg/tmp.yaml", CFG); time.sleep(3)

def budgeted(): time.sleep(1); return http("POST", B + "/v1/chat/completions", chat("ollama/gemma4:31b"), au("sk-hashed-test"))
got = [budgeted() for _ in range(4)]
print("key stored as a hash, budget of 60 tokens:", [s for s, _ in got], got[-1][1][:120].decode())
body = {"model": "local/qwen3:0.6b", "prompt": "hi", "max_tokens": 5}
print("/v1/completions: hermes", http("POST", B + "/v1/completions", body, au(K["hermes"]))[0], "| kmctl-ci", http("POST", B + "/v1/completions", body, au(K["kmctl-ci"]))[0])
print("GET, DELETE /v1/responses/{id}:", [http(m, B + "/v1/responses/resp_1", None, {**au(K["hermes"]), "x-model-provider": "local"})[0] for m in ("GET", "DELETE")])

reset(fail_prov="ollama", status=429); print("both keys return 429:", many(6)); reset(); print("right after both recover:", many(6))

text = open(CFG).read()
print("new key before reload:", embed("sk-new"), end=" ")
put(text.replace("      - {key: $VK_CLAUDE,", '      - {key: sk-new, metadata: {name: new}, allowedModels: ["embark/*"]}\n      - {key: $VK_CLAUDE,').replace("backendRequestTimeout: 120s", "backendRequestTimeout: 2s"))
print("| after:", embed("sk-new"))
reset(slow_prov="embark", sleep=4); t0 = time.time(); s = embed("sk-new")
print(f"2 s timeout against a 4 s provider: {s} after {time.time() - t0:.1f} s, {len(log())} upstream calls"); reset()
put(text.replace("llm:\n", "llm:\n  bogus: 1\n", 1)); print("broken config: the old one still serves:", embed("sk-new"))
put(text); print("key removed:", embed("sk-new"))

def admin(*args):
    return subprocess.run(["docker", "run", "--rm", "--network", "container:agwp-agentgateway", "curlimages/curl:8.16.0", "-s", "-m", "5", "-w", " [%{http_code}]", *args], capture_output=True, text=True).stdout
url = "http://127.0.0.1:15000/api/config"
out = admin(url); print("admin port from the gateway's own network, no login: GET", out[-5:], "| a provider key in the reply:", "up-ollama" in out, "| the virtual key names in the reply:", "kmctl-ci" in out)
print("  write:", admin("-X", "POST", "-H", "content-type: application/json", "-d", "{}", url)[-120:])
