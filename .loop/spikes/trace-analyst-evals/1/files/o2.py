"""Small client for the local throwaway OpenObserve. Synthetic data, local-only login."""
import base64, json, time, urllib.error, urllib.request
BASE = "http://127.0.0.1:15080/api/default/"
ROOT = ("root@example.com", "Spike-Pass_w0rd1")
def call(who, method, path, body=None):
    r = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None,
        {"content-type": "application/json", "authorization": "Basic " + base64.b64encode(":".join(who).encode()).decode()}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as x: code, raw = x.status, x.read()
    except urllib.error.HTTPError as e: code, raw = e.code, e.read()
    try: return code, json.loads(raw)
    except ValueError: return code, raw.decode()[:300]
def ok(who, method, path, body=None):
    c, b = call(who, method, path, body)
    assert c == 200, (method, path, c, b)
    return b
def account(name, role, grants):
    email = name + "@example.com"
    call(ROOT, "POST", "service_accounts", {"email": email, "first_name": name, "last_name": "job"})
    call(ROOT, "POST", "roles", {"role": role})
    grant(role, grants, add_users=[email])
    return email, ok(ROOT, "PUT", f"service_accounts/{email}?rotateToken=true", {})["token"]
def grant(role, add=(), remove=(), add_users=()):
    f = lambda gs: [{"object": o, "permission": p} for o, p in (g.split("=") for g in gs)]
    ok(ROOT, "PUT", "roles/" + role, {"add": f(add), "remove": f(remove), "add_users": list(add_users), "remove_users": []})
def config(name): return {"name": name, "dataType": "numeric", "description": "d", "numericRange": {"min": 0, "max": 1}}
def scorer(name, cfg, provider): return {"name": name, "description": "d", "scorer": {"type": "llm_judge",
    "template": "JUDGE from 0 to 1. Input: {{input}} Output: {{output}} Reply as JSON with keys score and reasoning.",
    "producesScoreConfigId": cfg["entityId"], "producesScoreConfigVersion": cfg["version"],
    "params": {"provider_id": provider, "model": "fake-judge", "temperature": 0.0, "output_parsing": "structured", "include_reasoning": True}}}
def item(text): return {"entryPoint": "manual", "input": text, "expectedOutput": "an answer", "tags": ["synthetic"]}
def experiment(name, ds, version, sc, provider, model="fake-a"): return {"name": name, "datasetId": ds, "datasetVersion": version,
    "scorers": [{"id": sc}], "trialCount": 1, "confirmCostEstimate": True,
    "task": {"type": "inline_prompt", "providerId": provider, "model": model, "messages": [{"role": "user", "content": "Answer: {{input}}"}]}}
def wait(who, eid, seconds=50):
    for _ in range(seconds):
        c, b = call(who, "GET", f"experiments/{eid}")
        if c != 200 or (b["experiment"]["executionStatus"] in ("completed", "failed", "cancelled") and b.get("scoringStatus", b["experiment"].get("scoringStatus")) not in ("pending", "running")): break
        time.sleep(1)
    return c, b
