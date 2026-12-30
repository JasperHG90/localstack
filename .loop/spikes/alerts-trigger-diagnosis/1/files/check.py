"""In the lab's Hermes image: two webhook routes, a secret each, one of them kept out of the chat's history.

Real: config loader, webhook adapter, history write, session store, Telegram text formatting.
Made up: the gateway runner, the Telegram connection.
"""
import asyncio, hashlib, hmac, importlib, json, os, sqlite3, sys, time, urllib.error, urllib.request
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from gateway.config import Platform, load_gateway_config
from gateway.platforms.base import SendResult
from gateway.platforms.webhook import WebhookAdapter
from gateway.session import SessionSource, SessionStore

M, D = "cluster-maintainer", "cluster-diagnostician"
NAME = "WEBHOOK_SECRET_DIAGNOSTICIAN"
SM, SD = os.environ["WEBHOOK_SECRET"], os.environ[NAME]
HOME = Path(os.environ["HERMES_HOME"])
failed = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, detail)
    if not ok:
        failed.append(what)


def post(route, text, secret, rid):
    """Signs as report.go does."""
    body = json.dumps({"text": text}, ensure_ascii=False).encode()
    now = str(int(time.time()))
    sig = hmac.new(secret.encode(), now.encode() + b"." + body, hashlib.sha256).hexdigest()
    r = urllib.request.Request(f"http://127.0.0.1:8644/webhooks/{route}", body, {
        "Content-Type": "application/json", "webhook-id": rid, "X-Webhook-Timestamp": now, "X-Webhook-Signature-V2": sig})
    try:
        with urllib.request.urlopen(r, timeout=30) as a:
            return a.status, json.loads(a.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def history():
    with sqlite3.connect(HOME / "state.db") as db:
        return db.execute("SELECT session_id, role, content FROM messages ORDER BY id").fetchall()


async def start_with(value):
    """Loads the config with this value for the second secret (None: unset) and starts the webhook."""
    if value is None:
        os.environ.pop(NAME, None)
    else:
        os.environ[NAME] = value
    a = WebhookAdapter(load_gateway_config().platforms[Platform.WEBHOOK])
    got = a._routes[D]["secret"]
    try:
        await a.connect()
        await a.disconnect()
        return got, "starts"
    except ValueError as e:
        return got, f"does not start: {e}"[:110]
    finally:
        os.environ[NAME] = SD


async def main():
    cfg = load_gateway_config()
    pc = cfg.platforms[Platform.WEBHOOK]
    routes = pc.extra["routes"]
    check("1 both routes load", set(routes) == {M, D} and pc.enabled)
    check("1 first route has no secret of its own and uses WEBHOOK_SECRET", "secret" not in routes[M] and pc.extra["secret"] == SM)
    check("1 second route has no mirror_to_session", "mirror_to_session" not in routes[D])
    check("2 the reference became the second secret", routes[D]["secret"] == SD)
    check("2 no secret in the file", SD not in (HOME / "config.yaml").read_text())

    session = SessionStore(HOME / "sessions", cfg).get_or_create_session(
        SessionSource(platform=Platform.TELEGRAM, chat_id="42", user_id="42", chat_type="dm"))
    print("    chat session made:", bool(session.session_id), "messages:", len(history()))

    a = WebhookAdapter(pc)
    a.handle_message = AsyncMock()
    a._dispatch_agent_run = AsyncMock()
    tg = MagicMock()
    tg.send = AsyncMock(return_value=SendResult(success=True))
    run = MagicMock()
    run.config = cfg
    run._authorization_adapter = lambda p, profile=None: tg if p == Platform.TELEGRAM else None
    run._shared_bot_target_allowed = lambda *x: True
    a.gateway_runner = run
    check("1 the listener starts", await a.connect())
    t = asyncio.to_thread

    def sent():
        return [c.args for c in tg.send.call_args_list]

    for route, secret, name in ((M, SD, "second secret on the first route"), (D, SM, "first secret on the second route")):
        code, _ = await t(post, route, "forged", secret, "f" + route)
        check("4 " + name + " is refused, nothing sent or stored", code in (401, 403, 404) and not sent() and not history(), code)

    code, answer = await t(post, D, "diagnosis one", SD, "d1")
    check("3 second secret on the second route is delivered", code == 200 and answer["status"] == "delivered" and sent() == [("42", "diagnosis one")], code)
    check("5 the diagnosis is not in the history", history() == [], len(history()))
    code, _ = await t(post, M, "maintainer one", SM, "m1")
    rows = history()
    check("5 control: the maintainer's report is in the history",
          code == 200 and len(rows) == 1 and rows[0][0] == session.session_id and "maintainer one" in rows[0][2], rows and rows[0][1:])

    hard = ("Likely cause: `job {event_type}` ran out of memory. {__raw__} {text} {{x}} ${HOME} \"quoted\" 'single' back\\slash\n\n"
            "**Next step**: raise *memory_max* in [the job](https://x.example/a_b?c=1&d=(2)).\n# Heading\n- a_b_c ~x~ > y | z = 1 + 2 - 3!\n"
            "```\nerror: {\"code\": 137}\n```\n<b>tag</b> & \u20ac \U0001f600\n")
    hard = (hard + "Line of a longer diagnosis, with a full stop. " * 40)[:1500]
    code, _ = await t(post, D, hard, SD, "d2")
    check("6 1500 hard characters reach the Telegram adapter unchanged, in one call", code == 200 and sent()[-1][1] == hard and len(sent()) == 3, len(hard))
    check("5 no model ran", not a.handle_message.called and not a._dispatch_agent_run.called)

    # The real Telegram adapter, with only the connection made up.
    real = importlib.import_module("plugins.platforms.telegram.adapter").TelegramAdapter(cfg.platforms[Platform.TELEGRAM])
    ids = iter(range(1, 99))
    real._bot = MagicMock()
    real._bot.send_message = AsyncMock(side_effect=lambda **k: MagicMock(message_id=next(ids)))
    real._bot.do_api_request = AsyncMock(return_value={"message_id": 900})
    tg.send = real.send
    for name, text in (("1500 hard characters", hard), ("5000 characters", ("A sentence of prose. " * 240)[:5000])):
        real._bot.send_message.reset_mock()
        code, _ = await t(post, D, text, SD, name.replace(" ", "-"))
        calls = [c.kwargs for c in real._bot.send_message.call_args_list]
        print(f"    Telegram messages for {name}: {len(calls)}, mode {[str(c.get('parse_mode')) for c in calls]}, lengths {[len(c['text']) for c in calls]}")
        if calls and text is hard:
            print("--- text given to Telegram, start\n" + calls[0]["text"][:640] + "\n---")
        check("6 " + name + " delivered by the real Telegram adapter", code == 200 and bool(calls), code)
    check("5 the history still holds only the maintainer's report", history() == rows)
    await a.disconnect()

    print("== the second secret missing")
    for label, value in (("unset", None), ("empty", ""), ("set", SD)):
        got, how = await start_with(value)
        kind = "the literal reference " + got if got.startswith("$") else "the secret" if got else "blank"
        print(f"{label}: route secret is {kind}; webhook {how}")


asyncio.run(main())
print("failed:", failed)
sys.exit(bool(failed))
