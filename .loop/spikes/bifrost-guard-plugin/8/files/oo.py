"""Read-only OpenObserve search. Credentials stay in memory."""
import base64, json, subprocess, time, urllib.error, urllib.request
URL = "https://openobserve.lab.orangecluster.nl"
def kv(f):
    for mount in ("secret", "kv"):
        r = subprocess.run(["vault", "kv", "get", f"-mount={mount}", f"-field={f}", "default/openobserve/root"], capture_output=True, text=True)
        if r.returncode == 0: return r.stdout.strip()
    raise SystemExit("vault read failed: " + r.stderr[:200])
AUTH = "Basic " + base64.b64encode(f"{kv('email')}:{kv('password')}".encode()).decode()
def req(path, body=None):
    q = urllib.request.Request(URL + path, json.dumps(body).encode() if body else None, {"Authorization": AUTH, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(q, timeout=120) as r: return json.load(r)
    except urllib.error.HTTPError as e: raise SystemExit(f"HTTP {e.code}: {e.read()[:500]!r}")
def sql(s, start, end, size=1000):
    return req("/api/default/_search?type=traces", {"query": {"sql": s, "start_time": int(start*1e6), "end_time": int(end*1e6), "from": 0, "size": size}})["hits"]
