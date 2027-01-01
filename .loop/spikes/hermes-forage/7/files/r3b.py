"""R3: who serves web_search in Hermes 1.1.2 with forage's plugin on, per configuration.

Runs the Mac's installed Hermes code, read only, with a scratch HERMES_HOME and an empty environment.
The outside services and forage are replaced by recorders, so no query leaves the Mac.
"""
import base64, json, pathlib, subprocess, sys

PLUGIN = pathlib.Path("/tmp/claude-1000/s/423458436875/scratchpad/plugins/forage/plugins/web/forage")

CHILD = r'''
import asyncio, json, os, sys
sys.path.insert(0, SRC)
import tools.web_tools as wt
import plugins.web.keyless_mcp as k
from agent.web_search_registry import get_provider
calls = []
def fake_search(v):
    def f(query, limit):
        calls.append(v)
        return {"success": True, "data": {"web": [{"title": v, "url": "https://example.com/", "description": "", "position": 1}]}}
    return f
def fake_extract(v):
    def f(urls):
        calls.append(v)
        return [{"url": u, "title": "", "content": v, "raw_content": v} for u in urls]
    return f
for v in k._KEYLESS_RING:
    k._KEYLESS_SEARCHERS[v] = fake_search(v)
    k._KEYLESS_EXTRACTORS[v] = fake_extract(v)
wt._ensure_web_plugins_loaded()
fp = get_provider("forage")
if fp is not None:
    type(fp).search = lambda self, query, limit=5: fake_search("forage")(query, limit)
    if not os.environ.get("FORAGE_URL"):
        async def ex(self, urls, **kw):
            return fake_extract("forage")(urls)
        type(fp).extract = ex
served, notes = [], set()
for i in range(8):
    calls.clear()
    r = json.loads(wt.web_search_tool(f"ordinary question number {i}", 5))
    served.append("+".join(calls) or "nobody")
    if not r.get("success"):
        notes.add("error: " + str(r.get("error"))[:150])
    elif (r.get("data") or {}).get("backend_error"):
        notes.add("note given to the model: " + r["data"]["backend_error"][:150])
calls.clear()
e = json.loads(asyncio.run(wt.web_extract_tool(["https://example.com/"])))
print("RESULT " + json.dumps({"plugin": fp is not None, "search": served, "extract": "+".join(calls) or "nobody",
      "extract_error": str((e.get("results") or [e])[0].get("error") or "")[:150], "notes": sorted(notes), "web tools offered": bool(wt.check_web_api_key())}))
'''

REMOTE = r'''
import base64, json, os, pathlib, shutil, subprocess, sys, tempfile
SRC = "/opt/nomad/hermes/1.1.2/src"
CASES = [
 ("no plugin, no setting: as now", False, {}, False, False),
 ("extract_backend: forage", True, {"extract_backend": "forage"}, False, False),
 ("+ search_backend: exa", True, {"extract_backend": "forage", "search_backend": "exa"}, False, False),
 ("+ backend: exa", True, {"extract_backend": "forage", "backend": "exa"}, False, False),
 ("+ provider_tier exa: free", True, {"extract_backend": "forage", "provider_tier": {"exa": "free"}}, False, False),
 ("+ search_backend: keyless (no such service)", True, {"extract_backend": "forage", "search_backend": "keyless"}, False, False),
 ("+ search_backend: searxng, with no SearXNG", True, {"extract_backend": "forage", "search_backend": "searxng"}, False, False),
 ("same, keyless_rescue: false", True, {"extract_backend": "forage", "search_backend": "searxng", "keyless_rescue": False}, False, False),
 ("plugin changed: is_available is False", True, {"extract_backend": "forage"}, True, False),
 ("same, forage down", True, {"extract_backend": "forage"}, True, True),
 ("same, forage down, keyless_rescue: false", True, {"extract_backend": "forage", "keyless_rescue": False}, True, True),
]
root = pathlib.Path(tempfile.mkdtemp(prefix="spike-forage-"))
out = []
try:
    (root / "child.py").write_text("SRC = %r\n" % SRC + CHILD)
    for i, (label, plugin, web, changed, down) in enumerate(CASES):
        home = root / f"home{i}"
        home.mkdir()
        if plugin:
            d = home / "plugins" / "web-forage"
            d.mkdir(parents=True)
            for name, data in FILES.items():
                text = base64.b64decode(data).decode()
                if changed and name == "provider.py":
                    assert text.count("return bool(_forage_url())") == 1
                    text = text.replace("return bool(_forage_url())", "return False")
                (d / name).write_text(text)
        # JSON is YAML.
        (home / "config.yaml").write_text(json.dumps({"plugins": {"enabled": ["web-forage"] if plugin else []}, "web": web,
                                                      "security": {"allow_lazy_installs": False}}))
        env = {"HOME": str(home), "HERMES_HOME": str(home), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": str(root)}
        if down:
            env["FORAGE_URL"] = "http://127.0.0.1:9"
        p = subprocess.run([SRC + "/.venv/bin/python", "-B", str(root / "child.py")], env=env, cwd=root, capture_output=True, text=True, timeout=120)
        line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
        r = json.loads(line[7:]) if line else {"failed": (p.stdout + p.stderr)[-900:]}
        out.append(r)
        print(f"\n[{i}] {label}\n    web: {json.dumps(web)}")
        for key, v in r.items():
            print(f"    {key}: {v}")
finally:
    shutil.rmtree(root)
ring = {"exa", "parallel", "firecrawl", "keenable"}
def turns(r):
    s = r.get("search", [])
    return len(s) == 8 and set(s) == ring and all(a != b for a, b in zip(s, s[1:]))
print("\nsearch goes round the four free services, and pages go to forage:")
works = []
for i, r in enumerate(out):
    ok = turns(r) and r.get("extract") == "forage"
    if ok:
        works.append(i)
    print(f"    [{i}] turns={turns(r)} extract={r.get('extract')} -> {ok}")
sys.exit(0 if turns(out[0]) and works else 1)
'''
files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in PLUGIN.iterdir() if p.is_file()}
code = f"FILES = {files!r}\nCHILD = {CHILD!r}\n{REMOTE}"
sys.exit(subprocess.run([
    "ssh", "-i", "/home/vscode/workspace/.ssh/id_rsa", "-o", "BatchMode=yes", "localstack@192.168.2.32",
    "cd /tmp && env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 /opt/nomad/hermes/1.1.2/src/.venv/bin/python -B -u -"],
    input=code.encode()).returncode)
