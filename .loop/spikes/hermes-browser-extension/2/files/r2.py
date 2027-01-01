"""R2: the same through HAProxy 3.1 with this repo's global, defaults and https_in, a self-signed certificate and WebSockets."""
import re, ssl, sys
from r1 import *
BASE = f"https://{HOST}:{EDGE}"
IDLE = int(os.environ.get("SPIKE_IDLE", "370"))
def edge_lines(): return (ME / "edge.log").read_text().splitlines()
def asked_paths():
    out = {}
    for line in edge_lines():
        m = re.search(r' (\d{3}|-1) \d+ - - (\S{4}) .*"([A-Z]+) (\S+) HTTP', line)
        if not m or "spike-probe" in line: continue
        path = re.sub(r"^https?://[^/]+", "", m[4]); q = path.partition("?"); path = q[0]
        path = re.sub(r"(/api/sessions/)[^/]+", r"\1{id}", path); path = re.sub(r"(/v1/runs/)[^/]+", r"\1{id}", path); path = re.sub(r"(/messages/)[^/]+", r"\1{id}", path)
        out.setdefault(f"{m[3]:7} {path}{'?…' if q[1] else ''}", {}).setdefault(m[1], 0); out[f"{m[3]:7} {path}{'?…' if q[1] else ''}"][m[1]] += 1
    return out
def ws_closed(): return [l for l in edge_lines() if "/control/ws" in l]
async def main():
    await serve(MODEL, model); await serve(PAGE, page)
    ext = unpack_extension(ME / "ext"); i = ext_id(ext); start_hermes(f"chrome-extension://{i}")
    async with aiohttp.ClientSession() as first: await gateway_up(first)
    start_haproxy(); await asyncio.sleep(3)
    probe = ssl.create_default_context(cafile=str(ME / "edge/c")); head = {"Host": f"{HOST}:{EDGE}", "Authorization": f"Bearer {KEY}"}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=900)) as http:
        b = Browser(http); b.start(ext, ME / "profile"); await asyncio.sleep(3)
        async def call(method, path, **k): return http.request(method, f"https://127.0.0.1:{EDGE}{path}", headers=head, ssl=probe, server_hostname=HOST, **k)
        async with await call("GET", "/v1/capabilities?spike-probe") as r: check(r.status == 200, "TLS through HAProxy with the test certificate")
        s, tab, panel = await connect(b, i, BASE, "remote"); check(panel, "the side panel opens")
        await control_on(panel)
        st = lambda: s.js("chrome.runtime.sendMessage({type:'HERMES_CONTROLLER_STATUS'})")
        say("controller:", {k: (await st()).get(k) for k in ("connected", "generation", "controlToolFamily", "lastConnectFailure")})
        await ask(panel, "SPIKE-STREAM please"); t, seen = time.time(), {}
        while time.time() - t < 25 and "part7" not in seen:
            text = await panel.js("document.body.innerText")
            for w in re.findall(r"part\d", text): seen.setdefault(w, round(time.time() - t, 1))
            await asyncio.sleep(0.2)
        say("parts shown in the panel at (s):", seen); check("part7" in seen and seen["part7"] - seen["part0"] > 4, "the answer streams in the panel part by part")
        await read_page(panel); await click_page(panel, tab)
        async with await call("POST", "/api/sessions?spike-probe", json={"title": "spike"}) as r: made = await r.json(); sid = (made.get("session") or made).get("id")
        async def silent():
            t = time.time()
            async with await call("POST", f"/api/sessions/{sid}/chat?spike-probe", json={"message": "SPIKE-LONG"}) as r: return r.status, round(time.time() - t), (await r.text())[:120].replace("\n", " ")
        quiet = asyncio.create_task(silent())
        before, closed = await st(), len(ws_closed()); say(f"idle for {IDLE} s, generation {before['generation']}")
        await asyncio.sleep(IDLE); after = await st()
        say("after idling:", {k: after.get(k) for k in ("connected", "generation", "lastConnectFailure")}, "sockets closed meanwhile:", len(ws_closed()) - closed)
        check(after["connected"] and after["generation"] == before["generation"] and len(ws_closed()) == closed, f"the same WebSocket lives after {IDLE} idle seconds")
        await read_page(panel, " after idling"); await click_page(panel, tab, " after idling")
        say("for comparison, a chat call WITHOUT streaming that waits as long:", await quiet)
        closed, t = len(ws_closed()), time.time(); n = len(model_calls); await ask(panel, "SPIKE-LONG please")
        async def over(): return len(model_calls) > n and "waited" in str(model_calls[-1]["messages"]) and model_calls[-1]["call"] is None
        await until(over, WAIT + 90, 1); got = results(); say(f"the turn took {time.time()-t:.0f} s; tools returned", [str(g)[:90] for g in got[-2:]])
        check(len(got) >= 2 and f'"waited": {WAIT}' in str(got[-2]) and "Canary 7741" in str(got[-1]), f"a tool call of {WAIT} s ends, and tab_snapshot works after it in the same turn")
        check(await until(lambda: panel.js("document.body.innerText.includes('final answer: {\"waited')"), 15), "the panel shows the answer of that turn")
        check(len(ws_closed()) == closed, "the WebSocket stayed open during that call")
        for sel in ("#historyButton", "#settingsButton"): say("opened", sel, await panel.js(f"(()=>{{const e=document.querySelector('{sel}');e?.click();return Boolean(e)}})()")); await asyncio.sleep(4)
        b.p.terminate(); b.p.wait(); await asyncio.sleep(2); say("WebSocket lines in HAProxy's log:"); [print("  ", re.sub(r"^\S+ ", "", l)[:230]) for l in ws_closed()]
        print("PATHS the extension asked for, with HAProxy's answers:"); [print("  ", k, v) for k, v in sorted(asked_paths().items())]
if __name__ == "__main__":
    try: asyncio.run(main())
    finally: stop_all()
    finish()
