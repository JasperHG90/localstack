"""Core of the model sidecar: Ollama Cloud's public model data as an agentgateway catalog. Sends no key."""
import json, sys, urllib.request
def get(path, body=None):
    q = urllib.request.Request("https://ollama.com/api/" + path, json.dumps(body).encode() if body else None, {"content-type": "application/json", "user-agent": "model-catalog"})
    return json.load(urllib.request.urlopen(q, timeout=20))
models = {}
for name in sorted(m["name"] for m in get("tags")["models"]):
    d = get("show", {"model": name}); caps = d.get("capabilities") or []
    ctx = [v for k, v in (d.get("model_info") or {}).items() if k.endswith(".context_length")]
    models[name] = {"rates": {"input": "0", "output": "0"}, "limits": {"context": ctx[0]} if ctx else {}, "modalities": {"input": ["text"] + ["image"] * ("vision" in caps), "output": ["text"]}, "capabilities": {"toolCall": "tools" in caps, "reasoning": "thinking" in caps}}
json.dump({"providers": {"ollama": {"models": models}}}, open(sys.argv[1], "w"))
print(len(models), "models,", sum(not m["limits"] for m in models.values()), "with no context size")
