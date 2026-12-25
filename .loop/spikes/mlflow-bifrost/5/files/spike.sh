#!/usr/bin/env bash
# Spike mlflow-bifrost R2: on Bifrost 2.7.0, does a global routing rule
# `virtual_key_name == "mlflow" && model == "gpt-5-mini"` send a request on an
# Ollama-only key to ollama/deepseek-v4.1-flash before governance refuses it?
# Runs two configs: A = ollama + gemini as in bifrost.hcl (no openai provider),
# B = A plus an `openai` provider. A fake upstream answers both providers and
# logs path, model and which provider key called it. Exits 0 only when, in A,
# both bare and openai/-prefixed gpt-5-mini reach the fake as
# deepseek-v4.1-flash via ollama, and a non-Ollama model on the key is refused.
set -u
S=$(mktemp -d)
IMG=docker.io/maximhq/bifrost:v2.7.0
cleanup() { docker rm -f mb4-bf mb4-fake >/dev/null 2>&1; docker network rm mb4net >/dev/null 2>&1; }
trap 'cleanup; rm -rf "$S"' EXIT

cat > "$S/fake.py" <<'PY'
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG = []
MODELS = ["deepseek-v4.1-flash", "gemma4:31b"]  # what ollama.com lists: no OpenAI names
class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _who(self):
        a = self.headers.get("authorization", "")
        return "ollama" if "ollamakey" in a else "openai" if "openaikey" in a else a[:20]
    def do_GET(self):
        if self.path == "/_log":
            return self._send(200, LOG)
        if self.path == "/_reset":
            LOG.clear(); return self._send(200, {})
        LOG.append({"method": "GET", "path": self.path, "key": self._who()})
        self._send(200, {"object": "list", "data": [{"id": m, "object": "model", "created": 0, "owned_by": "x"} for m in MODELS]})
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        try: body = json.loads(raw)
        except Exception: body = {}
        LOG.append({"method": "POST", "path": self.path, "key": self._who(), "model": body.get("model")})
        self._send(200, {"id": "x", "object": "chat.completion", "created": 0, "model": body.get("model"),
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "served-by:" + str(body.get("model"))}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    def log_message(self, *a): pass
ThreadingHTTPServer(("0.0.0.0", 11434), H).serve_forever()
PY

cat > "$S/client.py" <<'PY'
import base64, json, sys, time, urllib.error, urllib.request
BASE = "http://mb4-bf:8080"; FAKE = "http://127.0.0.1:11434"
ADMIN = {"Authorization": "Basic " + base64.b64encode(b"admin:spikepass123").decode(), "content-type": "application/json"}
def call(url, body=None, headers=ADMIN, method=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers,
                                 method=method or ("GET" if body is None else "POST"))
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except Exception as e: return -1, repr(e)
for _ in range(90):
    if call(BASE + "/health")[0] == 200: break
    time.sleep(1)
time.sleep(3)
out = {"rules": None, "cases": {}}
st, raw = call(BASE + "/api/governance/routing-rules")
try: out["rules"] = [(r["name"], r["priority"], r["cel_expression"]) for r in json.loads(raw).get("rules", [])]
except Exception: out["rules"] = [st, raw[:300]]
keys = {}
for name, pcs in (("mlflow", [{"provider": "ollama", "allowed_models": ["*"], "key_ids": ["*"], "weight": 1}]),
                  ("other", [{"provider": p, "allowed_models": ["*"], "key_ids": ["*"], "weight": 1}
                             for p in sys.argv[1].split(",")])):
    st, raw = call(BASE + "/api/governance/virtual-keys", {"name": name, "provider_configs": pcs})
    if st != 200:
        out["vk_" + name] = [st, raw[:400]]; continue
    keys[name] = json.loads(raw)["virtual_key"]["value"]
cases = [("mlflow", "gpt-5-mini"), ("mlflow", "openai/gpt-5-mini"), ("mlflow", "ollama/deepseek-v4.1-flash"),
         ("mlflow", "openai/gpt-4o-mini"), ("mlflow", "gpt-4o-mini"), ("mlflow", "gemini/gemini-2.5-flash"),
         ("other", "gpt-5-mini")]
for vk, model in cases:
    if vk not in keys: continue
    call(FAKE + "/_reset")
    st, raw = call(BASE + "/v1/chat/completions",
                   {"model": model, "messages": [{"role": "user", "content": "hi"}]},
                   {"Authorization": "Bearer " + keys[vk], "content-type": "application/json"})
    ri, content = None, None
    try:
        j = json.loads(raw); ri = j.get("extra_fields", {}).get("routing_info")
        content = j["choices"][0]["message"]["content"]
    except Exception: pass
    _, log = call(FAKE + "/_log")
    out["cases"][f"{vk} {model}"] = {"status": st, "content": content, "routing_info": ri,
        "upstream": [e for e in json.loads(log) if e["method"] == "POST"],
        "body": None if st == 200 else raw[:400]}
print(json.dumps(out))
PY

mkconfig() { # $1 = with openai provider (yes/no), $2 = fake ip
python3 - "$1" "$2" <<'PY'
import json, sys
openai, ip = sys.argv[1] == "yes", sys.argv[2]
net = {"base_url": f"http://{ip}:11434", "default_request_timeout_in_seconds": 30, "max_retries": 0, "allow_private_network": True}
cfg = {
 "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": True},
 "governance": {
  "auth_config": {"is_enabled": True, "admin_username": "env.BIFROST_ADMIN_USERNAME", "admin_password": "env.BIFROST_ADMIN_PASSWORD"},
  "routing_rules": [
   {"id": "mlflow-detect-issues", "name": "mlflow-detect-issues", "scope": "global", "priority": 9,
    "cel_expression": "virtual_key_name == \"mlflow\" && model == \"gpt-5-mini\"",
    "targets": [{"provider": "ollama", "model": "deepseek-v4.1-flash", "weight": 1}]},
   {"id": "not-router-passthrough", "name": "not-router-passthrough", "scope": "global", "priority": 10,
    "cel_expression": "virtual_key_name != \"router\"", "targets": [{"weight": 1}]}]},
 "providers": {"ollama": {"keys": [{"name": "ollama-personal", "value": "env.OLLAMA_KEY", "models": ["*"], "weight": 1.0,
                                     "ollama_key_config": {"url": f"http://{ip}:11434"}}], "network_config": net}},
 "config_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/config.db"}},
 "logs_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/logs.db"}}}
# gemini as in bifrost.hcl, so refusing gemini/ on the mlflow key is a governance answer
cfg["providers"]["gemini"] = {"keys": [{"name": "gemini-primary", "value": "env.OPENAI_KEY", "models": ["*"], "weight": 1.0}],
                              "network_config": net}
if openai:
    cfg["providers"]["openai"] = {"keys": [{"name": "openai-fake", "value": "env.OPENAI_KEY", "models": ["*"], "weight": 1.0}],
                                  "network_config": net}
print(json.dumps(cfg, indent=1))
PY
}

declare -A RES
for variant in A B; do
  cleanup
  docker network create mb4net >/dev/null
  docker create --name mb4-fake --network mb4net python:3.12-alpine python /tmp/fake.py >/dev/null
  docker cp "$S/fake.py" mb4-fake:/tmp/fake.py; docker cp "$S/client.py" mb4-fake:/tmp/client.py
  docker start mb4-fake >/dev/null
  ip=$(docker inspect -f '{{(index .NetworkSettings.Networks "mb4net").IPAddress}}' mb4-fake)
  if [ $variant = A ]; then mkconfig no "$ip" > "$S/config.json"; other=ollama
  else mkconfig yes "$ip" > "$S/config.json"; other=ollama,openai; fi
  docker create --name mb4-bf --network mb4net -e BIFROST_ADMIN_USERNAME=admin -e BIFROST_ADMIN_PASSWORD=spikepass123 \
    -e OLLAMA_KEY=ollamakey -e OPENAI_KEY=openaikey "$IMG" >/dev/null
  docker cp "$S/config.json" mb4-bf:/app/data/config.json
  docker start mb4-bf >/dev/null
  docker exec mb4-fake python /tmp/client.py "$other" > "$S/result.$variant.json" 2>"$S/client.$variant.err"
  echo "=== variant $variant ($([ $variant = A ] && echo 'ollama only, as bifrost.hcl' || echo 'plus openai provider')) ==="
  python3 -m json.tool "$S/result.$variant.json" || { cat "$S/client.$variant.err"; docker logs mb4-bf 2>&1 | tail -30; }
  echo "--- bifrost log lines mentioning routing/governance/error:"
  docker logs mb4-bf 2>&1 | grep -iE 'rout|govern|error|warn' | grep -v -i 'pricing' | tail -15
  cp "$S/result.$variant.json" "$S/keep.$variant.json"
done

python3 - "$S" <<'PY'
import json, sys
S = sys.argv[1]
def verdict(v):
    r = json.load(open(f"{S}/keep.{v}.json"))["cases"]
    def routed(c):
        x = r.get(c, {})
        return x.get("status") == 200 and x.get("upstream") == [{"method": "POST", "path": x["upstream"][0]["path"], "key": "ollama", "model": "deepseek-v4.1-flash"}] if x.get("upstream") else False
    refused = r.get("mlflow openai/gpt-4o-mini", {}).get("status") not in (200, None)
    gem = r.get("mlflow gemini/gemini-2.5-flash", {}).get("status") == 403
    res = {"bare gpt-5-mini routed": routed("mlflow gpt-5-mini"), "openai/gpt-5-mini routed": routed("mlflow openai/gpt-5-mini"),
           "openai/gpt-4o-mini refused": refused, "gemini refused 403": gem,
           "judge ollama/deepseek ok": r.get("mlflow ollama/deepseek-v4.1-flash", {}).get("status") == 200}
    print(v, res)
    return all(res.values())
a, b = verdict("A"), verdict("B")
print("RISK DOES NOT HOLD (config A, as bifrost.hcl)" if a else "RISK HOLDS for config A")
sys.exit(0 if a else 1)
PY
