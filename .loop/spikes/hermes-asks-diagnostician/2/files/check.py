import json, threading, sys, logging
from http.server import BaseHTTPRequestHandler, HTTPServer
seen=[]
class F(BaseHTTPRequestHandler):
    code=200
    def do_POST(s):
        seen.append((s.path, s.headers["a2a-version"], json.loads(s.rfile.read(int(s.headers["content-length"])))))
        b=json.dumps({"jsonrpc":"2.0","id":1,"result":{"task":{"id":"t","status":{"state":"TASK_STATE_COMPLETED"},"artifacts":[{"parts":[{"text":"Cause: made up"}]}]}}}).encode()
        s.send_response(F.code); s.send_header("content-length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
threading.Thread(target=HTTPServer(("127.0.0.1",8093),F).serve_forever,daemon=True).start()
from hermes_cli.config import load_config
from hermes_cli.plugins import discover_plugins
discover_plugins()
import model_tools
from hermes_cli.tools_config import _get_platform_tools
cfg=load_config()
for p in ("telegram","email","a2a","cron"):
    ts=_get_platform_tools(cfg,p); names=[t["function"]["name"] for t in model_tools.get_tool_definitions(sorted(ts), quiet_mode=True)]
    print(p, sorted(ts), "ask_diagnostician" in names, [n for n in names if n.startswith("a2a_")])
print(model_tools.handle_function_call("ask_diagnostician", {"question":"is anything down?"}, task_id="t"))
F.code=503; print(model_tools.handle_function_call("ask_diagnostician", {"question":"again"}, task_id="t"))
print(seen[0])
from agent.tool_executor import _resolve_concurrent_tool_timeout
from agent.deadline import resolve_timeout
print("limits", _resolve_concurrent_tool_timeout(), resolve_timeout("tools.sequential_call", default=1))
