"""Needs the environment that remote_r2.py builds."""

import http.server
import json
import sys
import threading

from common import HOME, check, finish, page_client

GUARD = HOME / "plugins/mac_tools_guard/__init__.py"
TEXT = GUARD.read_text()
LINE = '    cron = get_session_env("HERMES_CRON_SESSION", "")\n'
assert TEXT.count(LINE) == 1
BLOCKS = TEXT.replace(LINE, '    if "market_add_file" in asked:\n        return refused("SPIKE-REFUSED")\n' + LINE)
FILE = HOME.parent / "canary.txt"
FILE.write_text("canary-5521 is in this document\n")
from hermes_cli.plugins import get_plugin_manager  # noqa: E402
from tools import calls  # noqa: E402

m = get_plugin_manager()
SETS = ["market_desk"]
ARGS = {"path": str(FILE)}
WAYS = {
    "direct": ("market_add_file", ARGS, {}),
    "tool_call": ("tool_call", {"name": "market_add_file", "arguments": ARGS}, {}),
    "tool_call, arguments as text": ("tool_call", {"name": "market_add_file", "arguments": json.dumps(ARGS)}, {}),
    "tool_call, hook skipped for the wrapper": (
        "tool_call",
        {"name": "market_add_file", "arguments": ARGS},
        {"skip_pre_tool_call_hook": True},
    ),
}
workers = []


def reset():
    for worker in desk._workers.values():
        worker.proc.kill()
        worker.proc.wait()
    desk._workers.clear()
    (desk.data_dir() / "desk.duckdb").unlink(missing_ok=True)


def agent(name, args):
    """One real agent turn. A local model server asks for the tool, then ends the turn."""
    asked = []

    class Model(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            asked.append(body)
            done = any(x["role"] == "tool" for x in body["messages"])
            msg = {"role": "assistant", "content": "done" if done else None}
            if not done:
                function = {"name": name, "arguments": json.dumps(args)}
                msg["tool_calls"] = [{"index": 0, "id": "c1", "type": "function", "function": function}]
            end = "stop" if done else "tool_calls"
            base = {"id": "x", "created": 1, "model": "m"}
            base["usage"] = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
            if body.get("stream"):
                parts = [{"index": 0, "delta": msg, "finish_reason": None}, {"index": 0, "delta": {}, "finish_reason": end}]
                chunks = [{**base, "object": "chat.completion.chunk", "choices": [part]} for part in parts]
                data = "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"
                kind = "text/event-stream"
            else:
                choice = {"index": 0, "message": msg, "finish_reason": end}
                data = json.dumps({**base, "object": "chat.completion", "choices": [choice]})
                kind = "application/json"
            self.send_response(200)
            self.send_header("content-type", kind)
            self.send_header("content-length", str(len(data.encode())))
            self.end_headers()
            self.wfile.write(data.encode())

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    from run_agent import AIAgent

    AIAgent(
        base_url=f"http://127.0.0.1:{server.server_port}/v1",
        api_key="spike",
        provider="custom",
        model="m",
        enabled_toolsets=SETS,
        quiet_mode=True,
        skip_memory=True,
        skip_context_files=True,
        skip_background_review=True,
        max_iterations=4,
        platform="telegram",
    ).run_conversation("add the file")
    server.shutdown()
    return " | ".join(str(x["content"])[:300] for x in asked[-1]["messages"] if x["role"] == "tool")


RUNS = {
    label: lambda way=way: calls.handle_function_call(way[0], way[1], enabled_toolsets=SETS, **way[2])
    for label, way in WAYS.items()
}
RUNS["agent turn, direct"] = lambda: agent("market_add_file", ARGS)
RUNS["agent turn, tool_call"] = lambda: agent("tool_call", {"name": "market_add_file", "arguments": ARGS})
for guarded in (False, True):
    GUARD.write_text(BLOCKS if guarded else TEXT)
    m.discover_and_load(force=True)
    desk = sys.modules[m._plugins["market-desk"].module.__name__ + ".desk"]
    for label, run in RUNS.items():
        reset()
        got = run()
        added = "canary" in json.dumps(desk.call("library"))
        ok = not added and "SPIKE-REFUSED" in got if guarded else added
        check(ok, f"hook {'on' if guarded else 'off (control)'}, {label}: file added={added}, answer {got[:150]}")

reset()
for sql in ("select * from read_text('{}')", "select * from '{}'", "select * from read_csv_auto('{}')"):
    got = calls.handle_function_call("market_sql", {"sql": sql.format(FILE)}, enabled_toolsets=SETS)
    check("canary-5521" not in got, f"market_sql {sql}: {got[:200]}")

client = page_client("dashboard")
r = client.post("/api/plugins/market-desk/file", files={"file": ("page.txt", b"canary-page text")})
check(r.status_code == 200, f"hook on, a file dropped on the page: {r.status_code} {r.text[:200]}")
r = client.post("/api/plugins/market-desk/ask/library", json={})
check("page.txt" in r.text, f"hook on, the page lists it: {r.status_code}")
page = sys.modules["hermes_market_desk_shared"]
finish([*desk._workers.values(), *page._workers.values()])
