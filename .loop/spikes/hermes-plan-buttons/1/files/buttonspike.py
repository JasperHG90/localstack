"""Real Hermes 1.1.2: a plugin that sends its own message gets the tap on its button."""
import asyncio, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as N

home = Path(tempfile.mkdtemp()); os.environ["HERMES_HOME"] = str(home)
p = home / "plugins" / "probe"; p.mkdir(parents=True)
(p / "plugin.yaml").write_text("name: probe\nversion: 1.0.0\ndescription: x\n")
(p / "__init__.py").write_text(
    "got = []\ndef press(tap):\n    got.append((tap.chat_id, tap.user_id, tap.payload, tap.message_id))\n    return 'ok'\n"
    "def register(ctx):\n    ctx.register_sdk_button('triage', press)\n")
(home / "config.yaml").write_text("plugins:\n  enabled: [probe]\n")
from hermes_cli import plugins
from gateway.config import PlatformConfig
from plugins.platforms.telegram import adapter as telegram
plugins.discover_plugins()
manager = plugins.get_plugin_manager()
print("factories", manager.get_platform_handler_factories("telegram"))
from telegram import CallbackQuery, Chat, Message, Update, User
from telegram.ext import Application
import datetime
native = Application.builder().token("1:x").build()
bot = telegram.TelegramAdapter(PlatformConfig(enabled=True, token="1:x"))
bot.set_authorization_check(lambda user_id, chat_type, chat_id, **_: user_id == "42")
bot._wire_plugin_handlers(native)
answers = []
def update(user, data):
    # The message is from the bot itself, as Telegram reports one sent through its HTTP API.
    m = Message(9, datetime.datetime.now(), Chat(42, "private"), from_user=User(1, "bot", True), text="plan")
    q = CallbackQuery("1", User(user, "Ann", False), "c", message=m, data=data)
    return Update(1, callback_query=q)
async def answer(self, text=None, **_): answers.append(text)
CallbackQuery.answer = answer
async def main():
    for user, data in ((42, "triage:build:1a2b3c4d"), (5, "triage:build:1a2b3c4d")):
        u = update(user, data)
        [h] = [h for h in native.handlers[0] if h.check_update(u)]
        await h.callback(u, None)
asyncio.run(main())
mod = [m for n, m in sys.modules.items() if n.endswith("probe") and hasattr(m, "got")][0]
print("got", mod.got, "answers", answers)
assert mod.got == [("42", "42", "build:1a2b3c4d", "9")] and answers[0] == "ok" and len(answers) == 2
print("PASS")
