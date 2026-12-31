#!/bin/bash
# Every tool that reads, on the operator's real data, through the installed app. Prints counts and error types only.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
D=$(mktemp -d); cat > $D/c.py <<'P'
import asyncio, json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
OURS = ("macOS", "Shortcuts", "database", "never opened", "not running", "no ", "MacTools", "Telegram", "Signal", "script")
async def main():
    async with stdio_client(StdioServerParameters(command="/Applications/MacTools.app/Contents/MacOS/MacTools", args=["serve"])) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def ask(tool, **given):
                a = (await s.call_tool(tool, given)).content[0].text
                try: v = json.loads(a)
                except ValueError: print(tool, "->", a[:230]); return None
                print(tool, "->", f"{len(v)} items" if isinstance(v, list) else f"fields {sorted(v)}, text {len(str(v.get('text','')))}" if isinstance(v, dict) else type(v).__name__); return v
            await ask("calendars"); await ask("events", start="2026-12-31T00:00:00+01:00", end="2027-01-31T00:00:00+01:00"); await ask("reminder_lists"); await ask("reminders"); await ask("contacts", name="a")
            m = await ask("mail_search", days=400);  m and await ask("mail_read", id=m[0]["id"])
            n = await ask("notes_search"); await ask("notes_search", text="zzqq"); n and await ask("notes_read", id=n[0]["id"])
            for app in ("messages", "whatsapp", "signal", "telegram"):
                c = await ask(app + "_chats"); c and await ask(app + "_read", chat=c[0]["id"], limit=3)
            await ask("files_list"); await ask("spotify_now")
asyncio.run(main())
P
timeout() { perl -e 'alarm shift; exec @ARGV' "$@"; }
timeout 90 /opt/nomad/hermes/1.1.2/src/.venv/bin/python -I $D/c.py 2>$D/err; grep -E "^ *(│)? *[A-Za-z.]*(Error|Exception)\b|server.py:[0-9]+ in|line [0-9]+, in" $D/err | sed -E 's/(Error|Exception):.*/\1/' | sort | uniq -c | head -30; rm -rf $D
M
