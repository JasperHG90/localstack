#!/bin/bash
# The installed app: window in front, states, serve before/during/after, Maps without a Dock icon, certificate.
S=/tmp/claude-1000/s/239563633393/scratchpad
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
sed 's#os.path.expanduser("~/mac-tools-spike/out/MacTools.app")#"/Applications/MacTools.app"#' > /dev/null </dev/null
$M 'cat > $HOME/mac-tools-spike/live.py; cat > /dev/null' <<'P'
import asyncio, json, os, subprocess, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
APP = "/Applications/MacTools.app"; BIN = APP + "/Contents/MacOS/MacTools"
def js(code): return subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=30).stdout.strip()
def front(): return js('ObjC.import("AppKit"); ObjC.unwrap($.NSWorkspace.sharedWorkspace.frontmostApplication.localizedName)')
def icon(): return js('ObjC.import("AppKit"); ObjC.unwrap($.NSWorkspace.sharedWorkspace.runningApplications).filter(x=>ObjC.unwrap(x.localizedName)==="MacTools").map(x=>["Dock icon","accessory","none"][x.activationPolicy]).join()||"no app"')
def window(): return subprocess.run(["pgrep", "-f", f"^{BIN}$"], capture_output=True, text=True).stdout.split()
READ = '''const g=f=>{try{return f()}catch(e){return null}};const p=Application("System Events").processes.whose({name:"MacTools"})().find(p=>p.windows.length);
const find=(e,d)=>{const k=g(()=>e.uiElements())||[];if(k.length>8)return e;for(const c of k){if(d<8){const f=find(c,d+1);if(f)return f}}return null};
const box=find(p.windows[0],0);const deep=(e,d)=>{const t=g(()=>e.staticTexts.value())||[];const b=(g(()=>e.buttons.role())||[]).length;let o=t.concat(Array(b).fill("[button]"));if(d<4)(g(()=>e.groups())||[]).forEach(c=>{o=o.concat(deep(c,d+1))});return o};
JSON.stringify(box.groups().map(s=>deep(s,0)))'''
async def main():
    async with stdio_client(StdioServerParameters(command=BIN, args=["serve"])) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def ask(t, **a): return (await s.call_tool(t, a)).content[0].text
            tools = [t.name for t in (await s.list_tools()).tools]
            print("before: tools", len(tools), await ask("permissions"))
            subprocess.run(["open", "-a", "Finder"]); await asyncio.sleep(1.5); b = front()
            subprocess.run(["open", APP], check=True); await asyncio.sleep(9)
            print("front:", b, "->", front(), "| window process:", len(window()))
            print("during:", await ask("permissions"))
            perms, chats, listed, cuts, about = json.loads(js(READ))
            print("permissions:", perms); print("chats:", chats)
            names = [t for t in listed if t in tools]
            print("tools in window:", len(names), "all:", names == tools, "marks:", [listed[i-2] for i, t in enumerate(listed) if t == "asks you first"])
            print("shortcuts in window:", len(cuts), "from server:", len(json.loads(await ask("shortcuts_list")))); print("about:", about)
            js('Application("System Events").processes.whose({name:"MacTools"})().find(p=>p.windows.length).windows[0].buttons().find(b=>b.description()==="close button").actions.byName("AXPress").perform()')
            await asyncio.sleep(2); print("after close: window process:", len(window()), await ask("permissions"))
            trip = asyncio.create_task(ask("maps_travel", start="Rijksmuseum, Amsterdam", end="Domtoren, Utrecht", by="car")); seen = set()
            while not trip.done(): seen.add(await asyncio.to_thread(icon)); await asyncio.sleep(0.05)
            print("maps:", json.loads(await trip)["minutes"], "minutes; seen during it:", sorted(seen))
asyncio.run(asyncio.wait_for(main(), 75))
P
$M 'R=/opt/nomad/hermes; $R/1.1.2/src/.venv/bin/python -I $HOME/mac-tools-spike/live.py 2>&1 | tail -20
O="$HOME/Library/Application Support/MacTools"; for f in signal-secret telegram.json telegram.session; do [ -s "$O/$f" ] && echo "file $f: there" || echo "file $f: missing"; done
openssl x509 -in $R/mac-tools-key/cert.pem -noout -subject -enddate; stat -f "built %Sm" /Applications/MacTools.app/Contents/MacOS/MacTools; defaults read /Applications/MacTools.app/Contents/Info CFBundleShortVersionString'
