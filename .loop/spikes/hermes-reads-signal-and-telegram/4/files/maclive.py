import asyncio, json, sys, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
CALLS = {"permissions": {}, "calendars": {}, "events": {"start": "2027-01-01T00:00:00+01:00", "end": "2027-01-02T00:00:00+01:00"}, "reminder_lists": {}, "reminders": {}, "contacts": {"name": "a"}, "mail_search": {}, "mail_read": {"id": 1}, "notes_search": {}, "notes_read": {"id": 1}, "messages_chats": {}, "messages_read": {"chat": 1}, "whatsapp_chats": {}, "whatsapp_read": {"chat": 1}, "files_list": {}, "files_read": {"path": "Documents/none"}, "spotify_now": {}}
CALLS |= {name: {} for name in sys.argv[2:]}
async def main():
    server = StdioServerParameters(command=f"{sys.argv[1]}/Contents/MacOS/MacTools", args=["serve"], env={"HOME": "/opt/data", "PATH": "/usr/bin:/bin"})
    async with stdio_client(server) as (r, w), ClientSession(r, w) as session:
        await session.initialize()
        print(len((await session.list_tools()).tools), "tools")
        for name, given in CALLS.items():
            start = time.monotonic()
            answer = await session.call_tool(name, given)
            text = "".join(getattr(c, "text", "") for c in answer.content)
            error = getattr(answer, "is_error", getattr(answer, "isError", False))
            said = text.replace("\n", " ")[:170] if error or name in ("permissions", "spotify_now") else f"{len(json.loads(text))} found"
            print(f"  {name}: {'refused' if error else 'ok'} in {time.monotonic() - start:.1f}s: {said}")
asyncio.run(main())
