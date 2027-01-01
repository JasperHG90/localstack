"""R1: extension 0.5.0 and its plugin with Hermes 1.1.2: connect, attach, tab_snapshot, tab_click after Approve once; and the id."""
from panel import *
APPROVE = """(()=>{const v=e=>e&&!e.hidden&&e.getClientRects().length>0;const b=[...document.querySelectorAll('button')].filter(e=>v(e)&&/^Approve once$/i.test(e.textContent.trim()));
 return b.length?{n:b.length,id:b[0].id,why:document.querySelector('#browserControlStripDetail')?.textContent}:null})()"""
async def gateway_up(http):
    async def up():
        try:
            async with http.get(f"http://127.0.0.1:{GW}/health") as r: return r.status == 200
        except aiohttp.ClientError: return False
    return check(await until(up, 90), "Hermes 1.1.2 starts with the plugin enabled")
async def control_on(panel):
    await ask(panel, "hello there")
    check(await until(lambda: panel.js("document.body.innerText.includes('plain answer')"), 30), "a chat is answered in the panel")
    await panel.js("document.querySelector('#browserControlEnableButton').click()")
    return check(await until(lambda: panel.js("document.querySelector('#browserControlState').textContent==='READY'"), 20), "the tab is attached (control READY)")
def results(): return [m["content"] for m in model_calls[-1]["messages"] if m["role"] == "tool"]
async def read_page(panel, label=""):
    n = len(model_calls); await ask(panel, "SPIKE-READ please")
    async def done(): return any("tab_snapshot" in str(c["messages"][-1]) or c["messages"][-1]["role"] == "tool" for c in model_calls[n:])
    await until(done, 60); got = str(results()[-1] if results() else None)
    say("tab_snapshot returned:", got[:400].replace("\n", " "))
    return check("Canary 7741" in got, f"tab_snapshot returns the page's text{label}")
async def click_page(panel, tab, label="", approve=True):
    await asyncio.sleep(2); before = await tab.js("n.textContent"); await ask(panel, "SPIKE-CLICK please")
    seen = await until(lambda: panel.js(APPROVE), 30); say("approval asked:", seen)
    check(seen and await tab.js("n.textContent") == before, f"the click waits for approval, page unchanged{label}")
    if not seen: return say(await panel.js(STATE), results()[-1:])
    await asyncio.sleep(3); check(await tab.js("n.textContent") == before, f"still unchanged after 3 s{label}")
    if approve: await panel.js(f"[...document.querySelectorAll('button')].filter(e=>e.getClientRects().length&&/^Approve once$/i.test(e.textContent.trim()))[0].click()")
    async def ended(): return "tab_click" in str(model_calls[-1]["messages"]) and model_calls[-1]["call"] is None
    await until(ended, 45); await asyncio.sleep(1)
    say("tab_click returned:", str(results()[-1])[:300]); now = await tab.js("n.textContent")
    return check(int(now) == int(before) + bool(approve), f"page counted {before} -> {now} ({'approved' if approve else 'not approved'}){label}")
async def main():
    await serve(MODEL, model); await serve(PAGE, page)
    ext = unpack_extension(ME / "ext"); i = ext_id(ext)
    check("key" not in json.loads((ext / "manifest.json").read_text()), "the manifest has no key")
    start_hermes(f"chrome-extension://{i}")
    async with aiohttp.ClientSession() as http:
        b = Browser(http); b.start(ext, ME / "profile"); await gateway_up(http)
        check(await b.find(lambda t: i in t["url"]), f"Chrome's id {i} is SHA-256 of the folder's path, first 16 bytes as a-p")
        s, tab, panel = await connect(b, i, f"http://127.0.0.1:{GW}", "local")
        check(panel, "the side panel opens")
        await control_on(panel); say("tools offered to the model:", model_calls[0]["tools"])
        await read_page(panel); await click_page(panel, tab)
        await click_page(panel, tab, approve=False)
        b.p.terminate(); b.p.wait()
        import shutil
        for name, where in (("the same path in a new profile", ext), ("a copy in another folder", ME / "ext-copy"), ("a symlink to the first folder", ME / "ext-link")):
            if name.startswith("a copy"): shutil.copytree(ext, where, dirs_exist_ok=True)
            if name.startswith("a sym"): where.unlink(missing_ok=True); where.symlink_to(ext)
            b = Browser(http); b.start(where, ME / "profile2"); say(name)
            await asyncio.sleep(4); ids = {t["url"].split("/")[2] for t in await b.targets() if t["url"].startswith("chrome-extension") and t["url"].endswith("/background.js")}
            check(ext_id(where) in ids, f"{name}: id {ext_id(where)}"); say("same id as the first:", i in ids)
            b.p.terminate(); b.p.wait()
        shutil.rmtree(ME / "ext-copy", ignore_errors=True); (ME / "ext-link").unlink(missing_ok=True)
if __name__ == "__main__":
    try: asyncio.run(main())
    finally: stop_all()
    finish()
