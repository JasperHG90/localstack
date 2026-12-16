"""Recording upstream. One port per provider. Chat goes to a real Ollama; what
Ollama cannot serve (embed, rerank, systemone, Gemini native) is canned."""
import http.client, json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
NAMES = {9001: "ollama", 9002: "gemini", 9003: "typesafe", 9004: "embark", 9005: "local"}
LOG, CTL = [], {}
MODELS = {"ollama": ["clef:27b", "gpt-oss:120b", "deepseek-v4.1-flash", "mistral-large-4", "gemma4:31b", "inkling-2-small", "glm-5.3-flash"],
          "embark": ["embedding", "reranker"], "local": ["qwen3:0.6b"], "gemini": ["gemini-flash-latest"], "typesafe": ["jev-latest"]}
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, code, obj, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code); self.send_header("content-type", ctype); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        if "chunked" in (self.headers.get("transfer-encoding") or ""):
            b = b""
            while True:
                n = int(self.rfile.readline().split(b";")[0], 16); b += self.rfile.read(n); self.rfile.readline()
                if not n: return b
        return self.rfile.read(int(self.headers.get("content-length") or 0))
    def handle_any(self):
        raw = self.body(); prov = NAMES[self.server.server_port]
        if self.path == "/_log": return self.out(200, LOG)
        if self.path == "/_reset": LOG.clear(); CTL.clear(); return self.out(200, {})
        if self.path == "/_ctl": CTL.clear(); CTL.update(json.loads(raw)); return self.out(200, CTL)
        try: j = json.loads(raw)
        except Exception: j = None
        key = (self.headers.get("authorization") or "").removeprefix("Bearer ") or self.headers.get("x-goog-api-key") or self.headers.get("x-api-key")
        LOG.append({"prov": prov, "method": self.command, "path": self.path, "key": key, "body": j, "traceparent": self.headers.get("traceparent")})
        p = self.path.split("?")[0]
        if CTL.get("fail_key") == key or CTL.get("fail_prov") == prov:
            return self.out(CTL.get("status", 429), {"error": {"message": "injected", "type": "injected"}})
        if CTL.get("slow_prov") == prov: time.sleep(CTL["sleep"])
        if p.endswith("/models") or p.endswith("/api/tags"):
            if "v1beta" in p: return self.out(200, {"models": [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent"]} for m in MODELS[prov]]})
            return self.out(200, {"object": "list", "data": [{"id": m, "object": "model", "created": 0, "owned_by": prov} for m in MODELS[prov]]})
        if p.endswith("/systemone"):
            if CTL.get("slow_systemone"): time.sleep(CTL["slow_systemone"])
            s = json.dumps(j.get("state")); tier = "COMPLEX" if "sharded" in s else "MEDIUM" if "function" in s else "SIMPLE"
            return self.out(200, {"model": j.get("model"), "answers": {k: {"type": "choice", "choice": tier, "probabilities": {"SIMPLE": .05, "MEDIUM": .05, "COMPLEX": .05, tier: .9}, "confidence": .9} for k in j.get("questions", {})}, "usage": {"input_tokens": 10, "output_tokens": 1}})
        if p.endswith("/embeddings"):
            n = len(j["input"]) if isinstance(j["input"], list) else 1
            return self.out(200, {"object": "list", "model": j["model"], "data": [{"object": "embedding", "index": i, "embedding": [.1] * 384} for i in range(n)], "usage": {"prompt_tokens": 3, "total_tokens": 3}})
        if p.endswith("/rerank"):
            return self.out(200, {"id": "r", "model": j["model"], "results": [{"index": i, "relevance_score": 2.5 - 4 * i} for i in range(len(j["documents"]))], "usage": {"total_tokens": 5}})
        if ":generateContent" in p or ":streamGenerateContent" in p:
            r = {"candidates": [{"content": {"role": "model", "parts": [{"text": "gemini says hi"}]}, "finishReason": "STOP", "index": 0}], "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 3, "totalTokenCount": 7}, "modelVersion": "gemini-flash-latest"}
            return self.out(200, b"data: " + json.dumps(r).encode() + b"\r\n\r\n", "text/event-stream") if "stream" in p else self.out(200, r)
        if "/responses/" in p: return self.out(200, {"id": p.rsplit("/", 1)[1], "object": "response", "status": "completed", "output": []})
        if prov == "gemini": j = {**(j or {}), "model": "qwen3:0.6b"}; raw = json.dumps(j).encode(); p = "/v1/chat/completions"
        c = http.client.HTTPConnection("ollama", 11434, timeout=300)
        c.request(self.command, p, raw, {"content-type": "application/json"}); r = c.getresponse()
        self.send_response(r.status); self.send_header("content-type", r.getheader("content-type") or ""); self.send_header("connection", "close"); self.end_headers(); self.close_connection = True
        while (x := r.read1(65536)): self.wfile.write(x); self.wfile.flush()
    do_GET = do_POST = do_DELETE = do_PUT = handle_any
for port in NAMES: threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever).start()
