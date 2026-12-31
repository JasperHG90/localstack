#!/bin/bash
# The six new tools through the installed MacTools.app, asked by an MCP client. Public landmarks; counts instead of titles.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
D=$(mktemp -d); cat > $D/c.py <<'P'
import asyncio, json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
def text(r): return ("ERROR " if getattr(r,"is_error",getattr(r,"isError",False)) else "")+r.content[0].text
async def main():
    async with stdio_client(StdioServerParameters(command="/Applications/MacTools.app/Contents/MacOS/MacTools", args=["serve"])) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize(); print("tools", len((await s.list_tools()).tools))
            async def ask(tool, **given): return text(await s.call_tool(tool, given))
            print("search:", await ask("maps_search", text="Rijksmuseum, Amsterdam"))
            for by in ("car", "walk", "cycle", "transit"): print(by, await ask("maps_travel", start="Rijksmuseum, Amsterdam", end="Domtoren, Utrecht", by=by))
            print("plane:", await ask("maps_travel", start="a", end="b", by="plane"))
            names = await ask("shortcuts_list"); print("shortcuts in the folder:", names if names.startswith("ERROR") else len(json.loads(names)))
            print("not in the folder:", await ask("shortcuts_run", name="No such shortcut"))
            memos = await ask("voice_memos_search"); print("memos:", memos if memos.startswith("ERROR") else len(json.loads(memos)))
            one = await ask("voice_memos_read", id=1); print("read:", one if one.startswith("ERROR") else f"text of {len(json.loads(one)['text'])} characters")
asyncio.run(main())
P
/opt/nomad/hermes/1.1.2/src/.venv/bin/python -I $D/c.py 2>&1 | grep -E "^(tools|search|car|walk|cycle|transit|plane|shortcuts|not in|memos|read)\b" | cut -c1-400; rm -rf $D
echo "gateway registered: $(grep -h "MCP server 'mac'" /opt/data/logs/agent.log | tail -1 | grep -oE 'registered [0-9]+ tool')"
echo "rule in the running config:"; grep -A3 '"tools":' /opt/data/config.yaml | grep shortcuts
M
