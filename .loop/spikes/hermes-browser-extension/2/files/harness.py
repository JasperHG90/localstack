"""Throwaway Hermes 1.1.2, stand-in model, test page, HAProxy and Chromium with extension 0.5.0, all on loopback."""
import asyncio, hashlib, json, os, re, shutil, signal, subprocess, sys, tarfile, time
from pathlib import Path
import aiohttp
from aiohttp import web

ME = Path("/tmp/claude-1000/s/423458436875/scratchpad/browser-spike")
PAD = ME.parent
SRC = Path("/tmp/claude-1000/s/239563633393/scratchpad/hermes/src")
CHROME = ME / "chrome/chrome-linux-arm64/chrome"
KEY = "spike-" + "0123456789abcdef" * 3
HOST = "hermes-api.test"
GW, EDGE, MODEL, PAGE, CDP = 28642, 28443, 28001, 28002, 28222
WAIT = int(os.environ.get("SPIKE_WAIT", "320"))
T0 = time.time()
procs, failed = [], []

def say(*a): print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)
def check(ok, what):
    say("ok  " if ok else "FAIL", what)
    if not ok: failed.append(what)
    return ok
def ext_id(path):
    return "".join(chr(97 + int(c, 16)) for c in hashlib.sha256(os.path.realpath(path).encode()).hexdigest()[:32])

def unpack_extension(to):
    shutil.rmtree(to, ignore_errors=True); to.mkdir(parents=True)
    tar = PAD / "hbe-release/hermes-browser-extension-v0.5.0-chromium.tar.gz"
    assert hashlib.sha256(tar.read_bytes()).hexdigest() == "af25f7866d0e0d039f03fa223c606b885064b2fe4f88420a9b967f78fe2b01ff"
    with tarfile.open(tar) as tf: tf.extractall(to, filter="data")
    return to

# --- stand-in model: the last user message says what to do ---------------------------------------
model_calls = []
def plan(body):
    msgs = body["messages"]
    at = max((i for i, m in enumerate(msgs) if m["role"] == "user"), default=0)
    text = msgs[at]["content"] if at < len(msgs) else ""
    text = text if isinstance(text, str) else json.dumps(text)
    results = [m["content"] if isinstance(m["content"], str) else json.dumps(m["content"]) for m in msgs[at+1:] if m["role"] == "tool"]
    n = len(results)
    want = {"SPIKE-READ": ["tab_snapshot"], "SPIKE-CLICK": ["tab_snapshot", "tab_click"], "SPIKE-LONG": ["spike_wait", "tab_snapshot"]}
    for word, tools in want.items():
        if word in text:
            if n >= len(tools): return None, "final answer: " + " | ".join(r[:60] for r in results)
            args = {}
            if tools[n] == "tab_click":
                ref = re.search(r'button[^\n]{0,80}?Add one[^\n]{0,60}?(@?e\d+)|(@?e\d+)[^\n]{0,60}?Add one', results[0])
                args = {"ref": next(g for g in ref.groups() if g)} if ref else {"ref": "none-found"}
            offered = [t["function"]["name"] for t in body.get("tools") or []]
            return ((tools[n], args) if tools[n] in offered else ("tool_call", {"name": tools[n], "arguments": args})), None
    return None, "STREAM" if "SPIKE-STREAM" in text else "plain answer"

async def model(request):
    if request.method == "GET": return web.json_response({"object": "list", "data": [{"id": "stand-in", "context_length": 200000}]})
    body = await request.json(); call, text = plan(body)
    names = [t["function"]["name"] for t in body.get("tools") or []]
    model_calls.append({"tools": names, "call": call, "messages": body["messages"]})
    base = {"id": "x", "created": 1, "model": "stand-in", "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
    parts = [f"part{i} " for i in range(8)] if text == "STREAM" else [text]
    msg = {"role": "assistant", "content": None if call else "".join(parts)}
    if call: msg["tool_calls"] = [{"index": 0, "id": f"c{len(model_calls)}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]
    end = "tool_calls" if call else "stop"
    if not body.get("stream"): return web.json_response({**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": end}]})
    r = web.StreamResponse(headers={"content-type": "text/event-stream"}); await r.prepare(request)
    async def put(delta, fin=None): await r.write(b"data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}).encode() + b"\n\n")
    if call: await put(msg)
    else:
        for p in parts:
            await put({"role": "assistant", "content": p})
            if len(parts) > 1: await asyncio.sleep(1)
    await put({}, end); await r.write(b"data: [DONE]\n\n"); return r

async def page(request):
    return web.Response(content_type="text/html", text="""<!doctype html><title>Spike page</title><h1>Canary 7741 fruit stall</h1>
<button id=b onclick="n.textContent=+n.textContent+1;window.trusted=event.isTrusted">Add one</button><p>Count: <span id=n>0</span></p>""")

async def serve(port, handler):
    app = web.Application(client_max_size=1 << 26); app.router.add_route("*", "/{t:.*}", handler)
    r = web.AppRunner(app); await r.setup(); await web.TCPSite(r, "127.0.0.1", port).start(); return r

# --- Hermes ---------------------------------------------------------------------------------------
def start_hermes(origins):
    home = ME / "home"; shutil.rmtree(home, ignore_errors=True); (home / "plugins").mkdir(parents=True)
    got = subprocess.check_output(["git", "-C", str(PAD / "plugins/hermes-browser-extension"), "rev-parse", "HEAD"], text=True).strip()
    assert got == "a12b6f412fa40fd5676683689f7a3641a480866b", got
    assert subprocess.check_output(["git", "-C", str(SRC), "rev-parse", "HEAD"], text=True).startswith("d8778557d325")
    shutil.copytree(PAD / "plugins/hermes-browser-extension/companion-plugin", home / "plugins/hermes-browser-extension")
    w = home / "plugins/spike-wait"; w.mkdir()
    (w / "plugin.yaml").write_text("name: spike-wait\nversion: 1.0.0\ndescription: waits\nprovides_tools: [spike_wait]\n")
    (w / "__init__.py").write_text(f"""import json, time
def register(ctx):
    def wait(args, **k):
        time.sleep({WAIT}); return json.dumps({{"waited": {WAIT}}})
    ctx.register_tool(name="spike_wait", toolset="spike-wait", schema={{"name": "spike_wait", "description": "wait", "parameters": {{"type": "object", "properties": {{}}}}}}, handler=wait, description="wait")
""")
    (home / "config.yaml").write_text(json.dumps({
        "model": {"default": "stand-in", "provider": "custom", "base_url": f"http://127.0.0.1:{MODEL}/v1", "api_key": "spike", "context_length": 200000},
        "plugins": {"enabled": ["hermes-browser-extension", "spike-wait"]},
        "platform_toolsets": {"api_server": ["hermes-browser-extension", "spike-wait"]},
        "security": {"allow_lazy_installs": False}, "memory": {"memory_enabled": False, "user_profile_enabled": False}}))
    env = {"HERMES_HOME": str(home), "HOME": str(home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONPATH": str(SRC), "PYTHONDONTWRITEBYTECODE": "1",
           "API_SERVER_ENABLED": "true", "API_SERVER_KEY": KEY, "API_SERVER_HOST": "127.0.0.1", "API_SERVER_PORT": str(GW), "API_SERVER_CORS_ORIGINS": origins}
    log = open(ME / "gateway.log", "w")
    p = subprocess.Popen([str(ME / "venv/bin/python"), "-m", "hermes_cli.main", "gateway", "run"], cwd=home, env=env, stdout=log, stderr=log, start_new_session=True)
    procs.append(p); return p

# --- HAProxy: the repo's own global, defaults and https_in, one host, one backend like hermesgw -----
def start_haproxy():
    hcl = Path("deployments/infrastructure/services/haproxy.hcl").read_text()
    head = hcl[hcl.index("global\n    log stdout"):hcl.index("frontend http_in")]
    assert "timeout client  300s" in head and "timeout tunnel  3600s" in head
    bind = re.search(r"    bind \*:443 ssl crt /secrets/haproxy.pem\n", hcl).group(0)
    back = re.search(r"backend hermesgw\n((?:    .*\n)+)", hcl).group(1)
    d = ME / "edge"; d.mkdir(exist_ok=True)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={HOST}", "-addext", f"subjectAltName=DNS:{HOST}", "-keyout", d / "k", "-out", d / "c"], check=True, capture_output=True)
    (d / "haproxy.pem").write_text((d / "c").read_text() + (d / "k").read_text())
    # source 127.0.0.2: Hermes must see a peer that is not itself, as it does behind the real edge.
    back = re.sub(r"server hermesgw1 \S+ check", f"server hermesapi1 127.0.0.1:{GW} source 127.0.0.2 check", back)
    cfg = head + "frontend https_in\n" + bind.replace("*:443", f"127.0.0.1:{EDGE}").replace("/secrets/haproxy.pem", str(d / "haproxy.pem")) + \
        f"    acl is_hermesapi hdr(host),field(1,:) -i {HOST}\n    http-request deny deny_status 403 if is_hermesapi {{ path_beg /p/ /api/jobs /api/cron }}\n    use_backend hermesapi if is_hermesapi\n\nbackend hermesapi\n" + back
    (d / "haproxy.cfg").write_text(cfg); print(cfg, flush=True)
    h = ME / "hap"
    p = subprocess.Popen([str(h / "lib/ld-musl-aarch64.so.1"), "--library-path", f"{h}/lib:{h}/usr/lib", str(h / "usr/local/sbin/haproxy"), "-db", "-f", str(d / "haproxy.cfg")],
                         stdout=open(ME / "edge.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    procs.append(p); return p

# --- Chromium over its debug port -------------------------------------------------------------------
class Target:
    def __init__(s, ws): s.ws, s.n, s.wait, s.events = ws, 0, {}, []; s.task = asyncio.create_task(s.read())
    async def read(s):
        async for m in s.ws:
            d = json.loads(m.data)
            if "id" in d: 
                f = s.wait.pop(d["id"], None)
                if f and not f.done(): f.set_result(d)
            else: s.events.append(d)
    async def call(s, method, **params):
        s.n += 1; f = s.wait[s.n] = asyncio.get_running_loop().create_future()
        await s.ws.send_str(json.dumps({"id": s.n, "method": method, "params": params})); d = await asyncio.wait_for(f, 60)
        if "error" in d: raise RuntimeError(f"{method}: {d['error']}")
        return d["result"]
    async def js(s, code):
        r = await s.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True, userGesture=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", str(r["exceptionDetails"]))[:600])
        return r["result"].get("value")

class Browser:
    def __init__(s, http, port=CDP): s.http, s.port = http, port
    def start(s, ext, profile, *extra):
        shutil.rmtree(profile, ignore_errors=True)
        env = {"HOME": str(ME / "chromehome"), "PATH": "/usr/bin:/bin", "XDG_CONFIG_HOME": str(ME / "chromehome"), "XDG_CACHE_HOME": str(ME / "chromehome"), "TMPDIR": str(ME)}
        p = subprocess.Popen([str(CHROME), "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
            "--disable-component-update", "--mute-audio", f"--remote-debugging-port={s.port}", "--remote-debugging-address=127.0.0.1", f"--user-data-dir={profile}", "--disk-cache-size=10000000",
            f"--disable-extensions-except={ext}", f"--load-extension={ext}", "--disable-features=DisableLoadExtensionCommandLineSwitch",
            f"--host-resolver-rules=MAP {HOST} 127.0.0.1", "--ignore-certificate-errors", *extra, "about:blank"], stdout=open(ME / "chrome.log", "w"), stderr=subprocess.STDOUT, env=env, start_new_session=True)
        procs.append(p); s.p = p; return p
    async def targets(s):
        async with s.http.get(f"http://127.0.0.1:{s.port}/json/list") as r: return await r.json(content_type=None)
    async def find(s, test, timeout=20):
        async def look():
            try: return next((t for t in await s.targets() if test(t)), None)
            except aiohttp.ClientError: return None
        return await until(look, timeout)
    async def attach(s, t): 
        x = Target(await s.http.ws_connect(t["webSocketDebuggerUrl"], max_msg_size=0)); await x.call("Runtime.enable"); return x
    async def open(s, url):
        async with s.http.put(f"http://127.0.0.1:{s.port}/json/new?{url}") as r: return await s.attach(await r.json(content_type=None))

async def until(f, timeout=20, every=0.3):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = await f()
            if v: return v
        except RuntimeError as e: last = e
        await asyncio.sleep(every)
    return None

def stop_all():
    for p in reversed(procs):
        if p.poll() is None:
            try: os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError: pass
    for p in procs:
        try: p.wait(8)
        except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL)
    for d in ("profile", "profile2", "home", "chromehome", "edge"): shutil.rmtree(ME / d, ignore_errors=True)
def finish():
    print("RESULT:", "the risk holds: " + "; ".join(failed) if failed else "the risk does not hold", flush=True); sys.exit(bool(failed))
