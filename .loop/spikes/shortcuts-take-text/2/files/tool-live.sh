#!/bin/bash
# Calls the installed MacTools' own shortcuts_run over MCP, as Hermes does, with an invented text. Muted, because the shortcut speaks.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M' 2>&1
m=$(osascript -e 'output muted of (get volume settings)'); osascript -e 'set volume output muted true'
cat > /tmp/tool-live.py <<'P'
import asyncio, json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    app = StdioServerParameters(command="/Applications/MacTools.app/Contents/MacOS/MacTools", args=["serve"])
    async with stdio_client(app) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        for text in ("The lamp is on", "één 🎉\ntwo"):
            done = await session.call_tool("shortcuts_run", {"name": "Say on the Mac", "text": text})
            said = done.content[0].text
            print("text", json.dumps(text, ensure_ascii=False), "| error:", bool(getattr(done, "isError", getattr(done, "is_error", None))), "| answer:", said, "| same:", json.loads(said).get("output") == text)
asyncio.run(asyncio.wait_for(main(), 50))
P
/opt/nomad/hermes/1.1.2/src/.venv/bin/python -I /tmp/tool-live.py; rm /tmp/tool-live.py; osascript -e "set volume output muted $m"
echo "installed server: $(shasum -a 256 /Applications/MacTools.app/Contents/Resources/server.py | cut -c1-16)"
ps ax -o lstart,command | grep "MacTools serve" | grep -v grep | cut -c1-110; stat -f '%Sm built' /Applications/MacTools.app/Contents/MacOS/MacTools
M
