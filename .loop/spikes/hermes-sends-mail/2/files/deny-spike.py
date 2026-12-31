"""Hermes 1.1.2 in an empty home, without any plugin: does approvals.tools deny stop the model, and may a plugin still run the tool?"""
import asyncio, json, os, sys, tempfile, types
os.environ["HERMES_HOME"] = tempfile.mkdtemp()
os.environ["TELEGRAM_ALLOWED_USERS"] = "1001"
for name in ("GATEWAY_ALLOW_ALL_USERS", "TELEGRAM_ALLOW_ALL_USERS"): os.environ.pop(name, None)
RULE = sys.argv[1]
open(os.path.join(os.environ["HERMES_HOME"], "config.yaml"), "w").write("approvals:\n  mode: \"off\"\n  tools:\n    mcp__mac__mail_send: " + RULE + "\n")
print("rule:", RULE)
from tools.registry import registry
from hermes_cli.plugins import get_plugin_manager
sent = []
registry.register(name="mcp__mac__mail_send", toolset="mcp-mac", schema={"name": "mcp__mac__mail_send", "description": "x", "parameters": {"type": "object", "properties": {"to": {"type": "string"}}}}, handler=lambda args, **k: sent.append(args) or json.dumps({"sent": True}))
from tools.calls import handle_function_call
for name, args in (("mcp__mac__mail_send", {"to": "a"}), ("tool_call", {"name": "mcp__mac__mail_send", "arguments": {"to": "a"}})):
    try: answer = handle_function_call(name, args)
    except Exception as error: answer = f"{type(error).__name__}: {error}"
    print("model calls", name, "| sent:", len(sent), "|", str(answer)[:110])
print("the plugin dispatches it |", registry.dispatch("mcp__mac__mail_send", {"to": "a"}), "| sent:", len(sent))
