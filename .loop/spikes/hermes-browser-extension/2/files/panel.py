from harness import *
STATE = """(()=>{const q=s=>document.querySelector(s);return {status:q('#statusDetail')?.textContent, ctl:q('#browserControlState')?.textContent,
 card:q('#browserControlCardDetail')?.textContent, strip:q('#browserControlStripTitle')?.textContent, stripd:q('#browserControlStripDetail')?.textContent,
 prompt:!q('#promptInput')?.disabled, send:!q('#sendButton')?.disabled, body:document.body.innerText.replace(/\\s+/g,' ').slice(0,700)}})()"""
async def connect(b, i, base, mode):
    """Open the real side panel beside the test page and give it the address and the key."""
    s = await b.open(f"chrome-extension://{i}/request-permissions.html")
    await until(lambda: s.js("Boolean(globalThis.chrome?.storage?.local)"))
    await s.js(f"""chrome.storage.local.set({{hermesBrowserSettings:{{connectionSchemaVersion:1,connectionMode:'{mode}',connectionTransport:'{mode}-api',gatewayMode:'{mode}-api',
      gatewayUrl:'{base}',apiKey:'{KEY}',sessionStartMode:'new'}},hermesBrowserIntroSeen:true}})""")
    tab = await b.open(f"http://127.0.0.1:{PAGE}/")
    await until(lambda: tab.js("Boolean(document.querySelector('#b'))"))
    try: await s.js(f"chrome.tabs.query({{url:'http://127.0.0.1/*'}}).then(t=>Promise.all([chrome.sidePanel.setOptions({{tabId:t[0].id,path:'sidepanel.html',enabled:true}}),chrome.sidePanel.open({{tabId:t[0].id}})]))"); opened = True
    except RuntimeError as e: say("sidePanel.open:", str(e)[:200]); opened = False
    t = await b.find(lambda t: "/sidepanel.html" in t["url"], 10)
    say("side panel opened by Chrome:", opened and bool(t), t and t["type"])
    return s, tab, (await b.attach(t) if t else None)
async def ask(panel, text):
    await until(lambda: panel.js("(()=>{const p=document.querySelector('#promptInput'),b=document.querySelector('#sendButton');return Boolean(p&&b&&!p.disabled&&!b.disabled)})()"), 40)
    await asyncio.sleep(2)
    await panel.js(f"""(()=>{{const p=document.querySelector('#promptInput');p.focus();p.value={json.dumps(text)};p.dispatchEvent(new Event('input',{{bubbles:true}}));
      document.querySelector('#sendButton').click();return true}})()""")
