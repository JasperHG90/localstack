#!/bin/bash
# A normal open (no -n) of the copy with a window while `serve` runs from that same copy.
S=/tmp/claude-1000/s/239563633393/scratchpad
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
tar -C $S/window-spike -cf - main.swift window.swift server.py Info.plist build.sh | $M 'D=$HOME/mac-tools-spike; tar -C $D/src -xf -; R=/opt/nomad/hermes; bash $D/src/build.sh $D/src $R/mac-tools-key $D/out $R/1.1.2/src/.venv/bin/python; open -a Finder'
$M 'cat > $HOME/mac-tools-spike/c.py' <<'P'
import asyncio, os, subprocess, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
app = os.path.expanduser("~/mac-tools-spike/out/MacTools.app")
def pids():
    out = subprocess.run(["pgrep", "-fl", app + "/Contents/MacOS/MacTools"], capture_output=True, text=True).stdout
    return sorted(" ".join(["window" if len(l.split()) == 2 else l.split()[-1]]) for l in out.splitlines())
def dock():
    code = 'Application("System Events").processes.whose({name:"MacTools"})().map(p=>p.backgroundOnly()).join()'
    return subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True).stdout.strip() or "no app process"
def front():
    return subprocess.run(["osascript", "-l", "JavaScript", "-e", 'ObjC.import("AppKit"); ObjC.unwrap($.NSWorkspace.sharedWorkspace.frontmostApplication.bundleURL.path).split("/").pop()'], capture_output=True, text=True).stdout.strip()
async def main():
    async with stdio_client(StdioServerParameters(command=app + "/Contents/MacOS/MacTools", args=["serve"])) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def works(): return "error" if (x := await s.call_tool("permissions", {})) is None else x.content[0].text.count('"allowed"')
            print("serve alone:", pids(), "app processes:", dock(), "allowed", await works())
            subprocess.run(["open", app], check=True); await asyncio.sleep(6)
            print("after open:", pids(), "front:", front(), "allowed", await works())
            assert "window" in pids() and front() == "MacTools.app"
            subprocess.run(["osascript", "-l", "JavaScript", "-e", 'const w=Application("System Events").processes.whose({name:"MacTools"})().find(p=>p.windows.length).windows[0]; w.buttons().find(b=>b.description()==="close button").actions.byName("AXPress").perform()'], check=True)
            await asyncio.sleep(3)
            print("after close:", pids(), "allowed", await works())
            assert "window" not in pids() and await works() == 4
asyncio.run(asyncio.wait_for(main(), 50))
P
$M '/opt/nomad/hermes/1.1.2/src/.venv/bin/python -I $HOME/mac-tools-spike/c.py 2>&1 | sed "s#/Users/[^/ ]*#~#g" | tail -8; exit ${pipestatus[1]}'
