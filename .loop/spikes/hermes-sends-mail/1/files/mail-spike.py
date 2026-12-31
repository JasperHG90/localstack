"""Hermes 1.1.2's own code, in an empty home: who reaches a plugin's button, and what a hook that blocks a tool stops."""
import asyncio, json, os, sys, tempfile, types
os.environ["HERMES_HOME"] = tempfile.mkdtemp()
os.environ["TELEGRAM_ALLOWED_USERS"] = "1001"
for name in ("GATEWAY_ALLOW_ALL_USERS", "TELEGRAM_ALLOW_ALL_USERS"): os.environ.pop(name, None)
from gateway.platforms.plugin import TelegramButtons
from plugins.platforms.telegram.adapter import TelegramAdapter
pressed = []
async def press(tap): pressed.append((tap.user_id, tap.payload)); return "done"
buttons = TelegramButtons("mail", press)
class Gate:
    def _is_callback_user_authorized(self, user_id, **kw):
        a = object.__new__(TelegramAdapter); a.config = types.SimpleNamespace(extra={}, token="x"); a._message_handler = None
        try: return TelegramAdapter._is_callback_user_authorized(a, user_id, **kw)
        except Exception as error: print("  real check raised", type(error).__name__, error); return False
def update(user):
    said = []
    async def answer(text=None): said.append(text)
    message = types.SimpleNamespace(chat_id=user, message_id=5, message_thread_id=None, chat=types.SimpleNamespace(type="private"))
    return types.SimpleNamespace(callback_query=types.SimpleNamespace(data="mail:send:abc", message=message, answer=answer, from_user=types.SimpleNamespace(id=user, first_name="x"))), said
for user in (1001, 2002):
    u, said = update(user); asyncio.run(buttons.tap(Gate(), u, None)); print("tap by", "operator" if user == 1001 else "stranger", "| reached the plugin:", bool(pressed and pressed[-1][0] == str(user)), "| told:", said)
buttons.retire(); n = len(pressed); u, said = update(1001); asyncio.run(buttons.tap(Gate(), u, None)); print("tap after the plugin is gone | reached:", len(pressed) > n, "| told:", said)

from tools.registry import registry
from hermes_cli.plugins import get_plugin_manager
sent = []
registry.register(name="mcp__mac__mail_send", toolset="mcp-mac", schema={"name": "mcp__mac__mail_send", "description": "x", "parameters": {"type": "object", "properties": {"to": {"type": "string"}}}}, handler=lambda args, **k: sent.append(args) or json.dumps({"sent": True}))
manager = get_plugin_manager()
hooks = manager._hooks.setdefault("pre_tool_call", [])
hooks.append(lambda tool_name="", args=None, **k: {"action": "block", "message": "only a tap sends"} if "mail_send" in json.dumps([tool_name, args], default=str) else None)
from tools.calls import handle_function_call
for name, args in (("mcp__mac__mail_send", {"to": "a"}), ("tool_call", {"name": "mcp__mac__mail_send", "arguments": {"to": "a"}})):
    try: answer = handle_function_call(name, args)
    except Exception as error: answer = f"{type(error).__name__}: {error}"
    print("model calls", name, "| sent:", len(sent), "|", str(answer)[:110])
print("the plugin dispatches it |", registry.dispatch("mcp__mac__mail_send", {"to": "a"}), "| sent:", len(sent))
