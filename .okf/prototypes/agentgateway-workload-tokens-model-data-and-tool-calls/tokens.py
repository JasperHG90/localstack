"""Tokens and keys on one header, refusals, allowlists, the sidecar, rotation, and Vault being away."""
from lib import *
import os, subprocess
def call(tok, m="ollama/big", base=GW, h=None, **k): return http("POST", base + "/v1/chat/completions", chat(m, **k), h if h is not None else bear(tok))
def show(n, r): print(f"{n} | {r[0]} | {r[1][:110]}")
t = {r: mint(r, r) for r in ("hermes", "openobserve", "ci-demo", "short", "stranger", "wrong-aud")}
show("token hermes", call(t["hermes"])); show("key laptop, bearer", call("vk-laptop")); show("key laptop, x-api-key", call("", h={"x-api-key": "vk-laptop"}))
show("no credential", call("", h={})); show("unknown key", call("nope")); show("token for another audience", call(t["wrong-aud"])); show("valid token, caller not in the list", call(t["stranger"]))
a, b, c = t["hermes"].split("."); show("claims edited", call(".".join([a, base64.urlsafe_b64encode(json.dumps({"iss": "http://vault:8200/v1/identity/oidc", "aud": "agentgateway", "exp": 9999999999, "gateway_caller": "hermes"}).encode()).decode().rstrip("="), c])))
show("openobserve on a model outside its list", call(t["openobserve"], "embark/embedding")); show("ci-demo small", call(t["ci-demo"], "ollama/small")); show("ci-demo big", call(t["ci-demo"])); show("laptop on embark", http("POST", GW + "/v1/embeddings", {"model": "embark/embedding", "input": "a"}, bear("vk-laptop"))); show("hermes embeddings", http("POST", GW + "/v1/embeddings", {"model": "embark/embedding", "input": "a"}, bear(t["hermes"])))
print("another caller's role read with hermes's login:", http("GET", V + "/v1/identity/oidc/token/openobserve", None, {"x-vault-token": login("hermes")})[0])
show("Anthropic format, token as x-api-key only", http("POST", GW + "/anthropic/v1/messages", {**chat("ollama/big"), "max_tokens": 9}, {"x-api-key": t["hermes"]}))
show("Anthropic format, token as bearer", http("POST", GW + "/anthropic/v1/messages", {**chat("ollama/big"), "max_tokens": 9}, bear(t["hermes"])))
for wait in (0, 10, 60, 30):
    time.sleep(wait); show(f"5 s token, {wait} s later than the line above", call(t["short"]))
print("\n## sidecar")
show("caller sends a made-up key", call("placeholder", base=SIDE)); show("caller sends the laptop key, is it dropped", http("POST", SIDE + "/v1/embeddings", {"model": "embark/embedding", "input": "a"}, {"x-api-key": "vk-laptop"}))
s = time.time(); r = urllib.request.urlopen(urllib.request.Request(SIDE + "/v1/chat/completions", json.dumps(chat("ollama/big", stream=True)).encode(), {"content-type": "application/json", **bear("x")})); seen = [round(time.time() - s, 1) for l in r if b'"content"' in l]; print("stream chunks arrive at (s)", seen)
open("work/token/jwt", "w").write(mint("ci-demo", "ci-demo"))
for i in range(40):
    if call("x", base=SIDE)[0] == 403: print(f"token file swapped to ci-demo, first call under the new token within {i + 1} s"); break
    time.sleep(1)
else: print("token file swapped, the sidecar never picked it up")
open("work/token/jwt", "w").write(mint("hermes", "hermes")); time.sleep(5); show("file back to hermes", call("x", base=SIDE))
open("work/token/new", "w").write(mint("ci-demo", "ci-demo")); os.replace("work/token/new", "work/token/jwt"); time.sleep(5); show("file replaced by rename, as Nomad does, now ci-demo", call("x", base=SIDE))
open("work/token/new", "w").write(mint("hermes", "hermes")); os.replace("work/token/new", "work/token/jwt")
print("\n## Vault key rotation"); vault("POST", "identity/oidc/key/identity-tokens/rotate", {})
for n in (1, 2):
    show(f"token minted after rotation {n}, at once", call(mint("hermes", "hermes")))
    if n == 1: vault("POST", "identity/oidc/key/identity-tokens/rotate", {})
show("token from before both rotations", call(t["hermes"]))
print("\n## Vault away"); fresh = mint("hermes", "hermes"); subprocess.run(["docker", "pause", "agwt-vault"], capture_output=True)
show("running gateway, token", call(t["hermes"]))
subprocess.run(["docker", "restart", "agwt-gateway"], capture_output=True); time.sleep(15)
show("gateway restarted, token", call(t["hermes"])); show("gateway restarted, key", call("vk-laptop"))
print("gateway state:", subprocess.run(["docker", "inspect", "-f", "{{.State.Status}} exit {{.State.ExitCode}}", "agwt-gateway"], capture_output=True, text=True).stdout.strip(), "|", subprocess.run("docker logs --tail 3 agwt-gateway 2>&1 | cut -c1-400", shell=True, capture_output=True, text=True).stdout)
subprocess.run(["docker", "unpause", "agwt-vault"], capture_output=True)
if subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", "agwt-gateway"], capture_output=True, text=True).stdout.strip() != "true": subprocess.run(["docker", "start", "agwt-gateway"], capture_output=True)
for i in range(60):
    if call(t["hermes"])[0] == 200: print(f"Vault back, tokens work again after about {i * 2} s"); break
    time.sleep(2)
else: show("Vault back for 120 s, token", call(t["hermes"]))
