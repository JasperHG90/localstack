"""Spike openobserve-bifrost-llm R2: does o2-ai's gateway mode work against Bifrost?

Chain (the agent sits on an --internal docker network, so it has no egress):
  o2-ai v0.80.1 agent -> capture proxy (logs method, path, headers, body) ->
  Bifrost 2.7.0 (auth on, enforce_auth_on_inference, sqlite) -> fake ollama upstream.

A virtual key `openobserve` limited to ollama/deepseek-v4.1-flash is made over the
admin API and given to the agent as O2_AI_API_KEY. Two agent runs: O2_AI_MODEL as
`ollama/deepseek-v4.1-flash` and as bare `deepseek-v4.1-flash`. Each run sends one
/o2-ai/query/stream request. Secrets are printed only as match/no-match.

Exits 0 only when, for the provider-prefixed model, the agent POSTs
/v1/chat/completions with Authorization: Bearer <virtual key>, and Bifrost answers
200 after reaching the upstream as deepseek-v4.1-flash.
"""

import json
import subprocess
import sys
import time

AGENT_IMG = "ghcr.io/openobserve/o2-ai:v0.80.1"
BF_IMG = "docker.io/maximhq/bifrost:v2.7.0"
PY_IMG = "python:3.12-alpine"
NET = "o2s-net"  # internal: agent and capture proxy, no egress
BFNET = "o2s-bfnet"  # proxy and Bifrost; Bifrost needs egress for its pricing sync at start
FAKE, BF, AGENT = "o2s-fake", "o2s-bf", "o2s-agent"

FAKE_PY = r'''
import hashlib, json, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
LOG = {"proxy": [], "upstream": []}
SECRET = {"authorization", "x-bf-vk", "x-api-key", "api-key"}
def mask(h):
    out = {}
    for k, v in h.items():
        if k.lower() in SECRET:
            scheme, _, tok = v.partition(" ") if " " in v else ("", "", v)
            out[k.lower()] = (scheme + " " if scheme else "") + "sha256:" + hashlib.sha256(tok.encode()).hexdigest()[:12]
        else:
            out[k.lower()] = v
    return out
def summ(raw):
    try: b = json.loads(raw)
    except Exception: return {"raw_len": len(raw)}
    if not isinstance(b, dict): return {"type": type(b).__name__}
    return {"keys": sorted(b), "model": b.get("model"), "stream": b.get("stream"),
            "n_messages": len(b.get("messages") or []), "n_tools": len(b.get("tools") or []),
            "tool_names_sample": [t.get("function", {}).get("name") for t in (b.get("tools") or [])][:8]}

class Up(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/_log": return self._json(200, LOG)
        LOG["upstream"].append({"method": "GET", "path": self.path})
        self._json(200, {"object": "list", "data": [{"id": "deepseek-v4.1-flash", "object": "model", "created": 0, "owned_by": "x"}]})
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0) or 0))
        s = summ(raw); LOG["upstream"].append({"method": "POST", "path": self.path, **s})
        model = s.get("model")
        if s.get("stream"):
            self.send_response(200); self.send_header("content-type", "text/event-stream")
            self.send_header("connection", "close"); self.end_headers()
            for ch in ({"role": "assistant", "content": "ok"}, {}):
                fr = "stop" if not ch else None
                d = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": model,
                     "choices": [{"index": 0, "delta": ch, "finish_reason": fr}]}
                self.wfile.write(b"data: " + json.dumps(d).encode() + b"\n\n")
            u = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": model, "choices": [],
                 "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
            self.wfile.write(b"data: " + json.dumps(u).encode() + b"\n\ndata: [DONE]\n\n"); self.wfile.flush()
            self.close_connection = True
            return
        self._json(200, {"id": "x", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    def log_message(self, *a): pass

class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _fwd(self, method):
        raw = self.rfile.read(int(self.headers.get("content-length", 0) or 0)) if method == "POST" else None
        entry = {"method": method, "path": self.path, "headers": mask(dict(self.headers)), "body": summ(raw) if raw else None}
        LOG["proxy"].append(entry)
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection")}
        req = urllib.request.Request("http://o2s-bf:8080" + self.path, data=raw, headers=hdr, method=method)
        try:
            r = urllib.request.urlopen(req, timeout=60); code, body, ct = r.status, r.read(), r.headers.get("content-type", "")
        except urllib.error.HTTPError as e:
            code, body, ct = e.code, e.read(), e.headers.get("content-type", "")
        entry["bifrost_status"] = code
        if code != 200: entry["bifrost_body"] = body[:400].decode("utf-8", "replace")
        else:
            try:
                j = json.loads(body); entry["routing_info"] = j.get("extra_fields", {}).get("routing_info")
            except Exception: entry["bifrost_body_head"] = body[:200].decode("utf-8", "replace")
        self.send_response(code); self.send_header("content-type", ct or "application/json")
        self.send_header("content-length", str(len(body))); self.send_header("connection", "close"); self.end_headers()
        self.wfile.write(body); self.close_connection = True
    def do_POST(self): self._fwd("POST")
    def do_GET(self): self._fwd("GET")
    def log_message(self, *a): pass

threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 9000), Proxy).serve_forever, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 11434), Up).serve_forever()
'''

CLIENT_PY = r'''
import base64, json, sys, time, urllib.request, urllib.error
def call(url, body=None, headers=None, method=None, timeout=60):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
        headers=headers or {}, method=method or ("GET" if body is None else "POST"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
    except Exception as e: return -1, repr(e)
mode = sys.argv[1]
if mode == "mkkey":
    for _ in range(90):
        if call("http://o2s-bf:8080/health")[0] == 200: break
        time.sleep(1)
    time.sleep(2)
    admin = {"Authorization": "Basic " + base64.b64encode(b"admin:spikepass123").decode(), "content-type": "application/json"}
    st, raw = call("http://o2s-bf:8080/api/governance/virtual-keys", {"name": "openobserve",
        "provider_configs": [{"provider": "ollama", "allowed_models": ["deepseek-v4.1-flash"], "key_ids": ["*"], "weight": 1}]}, admin)
    if st != 200: print("ERR", st, raw[:300], file=sys.stderr); sys.exit(1)
    print(json.loads(raw)["virtual_key"]["value"])
elif mode == "log":
    print(call("http://127.0.0.1:11434/_log")[1])
'''

ASK_PY = r'''
import json, time, urllib.request, urllib.error
for _ in range(60):
    try:
        if urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2).status == 200: break
    except Exception: pass
    time.sleep(1)
req = urllib.request.Request("http://127.0.0.1:8000/o2-ai/query/stream",
    data=json.dumps({"query": "Reply with the word ok.", "org_id": "default"}).encode(),
    headers={"content-type": "application/json", "authorization": "Basic dummy-user-token"}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=120) as r: body = r.read().decode()
    print("status", r.status); print(body[:1500])
except urllib.error.HTTPError as e:
    print("status", e.code); print(e.read().decode()[:1500])
except Exception as e:
    print("error", repr(e))
'''


def sh(*args, check=True, capture=True, input=None):
    r = subprocess.run(list(args), capture_output=capture, text=True, input=input)
    if check and r.returncode != 0:
        raise SystemExit(f"command failed: {args[:4]}... rc={r.returncode}\n{r.stderr[-800:]}")
    return r.stdout


def cleanup():
    for c in (AGENT, BF, FAKE):
        subprocess.run(["docker", "rm", "-f", c], capture_output=True)
    for n in (NET, BFNET):
        subprocess.run(["docker", "network", "rm", n], capture_output=True)


def bifrost_config(fake_ip):
    net = {"base_url": f"http://{fake_ip}:11434", "default_request_timeout_in_seconds": 30,
           "max_retries": 0, "allow_private_network": True}
    return {
        "client": {"drop_excess_requests": False, "enable_logging": True, "enforce_auth_on_inference": True},
        "governance": {"auth_config": {"is_enabled": True, "admin_username": "env.BIFROST_ADMIN_USERNAME",
                                       "admin_password": "env.BIFROST_ADMIN_PASSWORD"}},
        "providers": {"ollama": {"keys": [{"name": "ollama-personal", "value": "env.OLLAMA_KEY", "models": ["*"],
                                           "weight": 1.0, "ollama_key_config": {"url": f"http://{fake_ip}:11434"}}],
                                 "network_config": net}},
        "config_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/config.db"}},
        "logs_store": {"enabled": True, "type": "sqlite", "config": {"path": "/app/data/logs.db"}},
    }


def run_agent(vk, model):
    subprocess.run(["docker", "rm", "-f", AGENT], capture_output=True)
    sh("docker", "run", "-d", "--name", AGENT, "--network", NET,
       "-e", "O2_AI_GATEWAY_ENABLED=true", "-e", f"O2_AI_GATEWAY_URL=http://{FAKE}:9000",
       "-e", f"O2_AI_API_KEY={vk}", "-e", f"O2_AI_MODEL={model}",
       "-e", f"O2_TOOL_API_URL=http://{FAKE}:5080/api/default/mcp", AGENT_IMG)
    out = sh("docker", "exec", AGENT, "python", "-c", ASK_PY, check=False)
    time.sleep(2)
    logs = subprocess.run(["docker", "logs", AGENT], capture_output=True, text=True)
    agent_log = (logs.stdout + logs.stderr).replace(vk, "<VK>")
    log = json.loads(sh("docker", "exec", FAKE, "python", "-c", CLIENT_PY, "log"))
    return out.replace(vk, "<VK>"), agent_log, log


def main():
    import hashlib
    cleanup()
    try:
        sh("docker", "network", "create", "--internal", NET)
        sh("docker", "network", "create", BFNET)
        sh("docker", "run", "-d", "--name", FAKE, "--network", BFNET, PY_IMG, "python", "-c", FAKE_PY)
        sh("docker", "network", "connect", NET, FAKE)
        fake_ip = sh("docker", "inspect", "-f", "{{(index .NetworkSettings.Networks \"%s\").IPAddress}}" % BFNET, FAKE).strip()
        sh("docker", "create", "--name", BF, "--network", BFNET, "-e", "BIFROST_ADMIN_USERNAME=admin",
           "-e", "BIFROST_ADMIN_PASSWORD=spikepass123", "-e", "OLLAMA_KEY=ollamakey", BF_IMG)
        import tempfile
        fd, cfg_path = tempfile.mkstemp(suffix=".json")
        with open(fd, "w") as f:
            json.dump(bifrost_config(fake_ip), f)
        sh("docker", "cp", cfg_path, f"{BF}:/app/data/config.json")
        sh("docker", "start", BF)
        vk = sh("docker", "exec", FAKE, "python", "-c", CLIENT_PY, "mkkey").strip()
        vk_hash = "sha256:" + hashlib.sha256(vk.encode()).hexdigest()[:12]
        print(f"virtual key made (value hidden), hash {vk_hash}")

        verdict = {}
        seen = 0
        for model in ("ollama/deepseek-v4.1-flash", "deepseek-v4.1-flash"):
            print(f"\n===== O2_AI_MODEL={model} =====")
            resp, agent_log, log = run_agent(vk, model)
            new_proxy = log["proxy"][seen:]
            seen = len(log["proxy"])
            print("--- agent response (first 1500 chars):")
            print(resp)
            print("--- requests the agent sent to the gateway URL, and Bifrost's answer:")
            for e in new_proxy:
                print(json.dumps(e, indent=1))
            print("--- upstream (fake ollama) requests so far:")
            for e in log["upstream"]:
                print(json.dumps(e))
            print("--- agent log lines mentioning title/litellm/error/anthropic:")
            for line in agent_log.splitlines():
                if any(w in line.lower() for w in ("title", "anthropic", "error", "gateway", "litellm", "mcp")):
                    print("   ", line[:300])
            chat = [e for e in new_proxy if e["method"] == "POST"]
            ok = bool(chat) and all(
                e["path"] == "/v1/chat/completions"
                and e["headers"].get("authorization") == f"Bearer {vk_hash}"
                for e in chat)
            verdict[model] = {
                "posted": len(chat),
                "path_and_bearer_ok": ok,
                "x-ai-eg-model": sorted({e["headers"].get("x-ai-eg-model") for e in chat if e["headers"].get("x-ai-eg-model")}),
                "body_models": sorted({str(e["body"].get("model")) for e in chat if e.get("body")}),
                "bifrost_status": [e.get("bifrost_status") for e in chat],
            }
        up_models = [e.get("model") for e in log["upstream"] if e["method"] == "POST"]
        print("\n===== VERDICT =====")
        print(json.dumps(verdict, indent=1))
        print("upstream POST models:", up_models)
        p = verdict["ollama/deepseek-v4.1-flash"]
        good = p["path_and_bearer_ok"] and p["bifrost_status"] and all(s == 200 for s in p["bifrost_status"]) \
            and "deepseek-v4.1-flash" in up_models
        print("RISK DOES NOT HOLD with O2_AI_MODEL=ollama/deepseek-v4.1-flash" if good else "RISK HOLDS")
        return 0 if good else 1
    finally:
        cleanup()


if __name__ == "__main__":
    sys.exit(main())
