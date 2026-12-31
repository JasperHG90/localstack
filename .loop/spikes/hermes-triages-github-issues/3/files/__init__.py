"""Spike plugin: a guard by session, a tool that sends a draft to Telegram, a command that approves it."""
import asyncio, json, os, pathlib, threading, time, urllib.request

WORK = pathlib.Path(os.environ["SPIKE_WORK"])
CHAT = os.environ["SPIKE_CHAT"]
LOCK = threading.Lock()
CTX = None


def log(kind, **fields):
    with LOCK, open(WORK / "plugin.jsonl", "a") as f:
        f.write(json.dumps({"t": time.time(), "kind": kind, "pid": os.getpid(), **fields}, default=str) + "\n")


def seen():
    from gateway.session_context import get_session_env
    names = ("PLATFORM", "USER_ID", "CHAT_NAME", "CHAT_ID")
    out = {n.lower(): get_session_env(f"HERMES_SESSION_{n}", "") for n in names}
    out["cron"] = get_session_env("HERMES_CRON_SESSION", "")
    out["child"] = CTX.in_delegated_child()
    return out


def guard(tool_name="", args=None, **_):
    who = seen()
    allowed = json.loads((WORK / "allowed.json").read_text())
    webhook = who["platform"] == "webhook"
    block = webhook and tool_name not in allowed
    log("hook", tool=tool_name, args=args, blocked=block, **who)
    if webhook and "m_raise" in json.dumps(args or {}):
        raise RuntimeError("the guard broke")
    if block:
        return {"action": "block", "message": f"REFUSED-BY-GUARD {tool_name}"}


def send_live(text):
    """The connected Telegram adapter of this gateway; no call to Hermes's mirror."""
    from gateway.config import Platform
    from gateway.run import _gateway_runner_ref
    runner = _gateway_runner_ref()
    adapter = runner.adapters[Platform.TELEGRAM]
    loop = runner._gateway_loop
    r = asyncio.run_coroutine_threadsafe(adapter.send(CHAT, text), loop).result(60)
    return {"success": r.success, "error": r.error, "id": r.message_id}


def send_plain(text):
    """The Bot API itself, without a parse mode: 4096 UTF-16 units a message, and no Hermes code."""
    pieces, size = [""], 0
    for char in text:
        width = 2 if ord(char) > 0xFFFF else 1
        if size + width > 4096:
            pieces, size = pieces + [""], 0
        pieces[-1] += char
        size += width
    url = f"{os.environ['SPIKE_TELEGRAM']}/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
    for piece in pieces:
        body = json.dumps({"chat_id": CHAT, "text": piece, "link_preview_options": {"is_disabled": True}}).encode()
        urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=20).close()
    return {"pieces": len(pieces)}


def send_tool(text):
    from gateway.outbound.send import send_message_tool
    return json.loads(send_message_tool({"action": "send", "target": f"telegram:{CHAT}", "message": text}))


def hand_in(args, **_):
    text = (WORK / "drafts" / args["draft"]).read_text()
    how = {"live": send_live, "plain": send_plain, "tool": send_tool,
           "post": lambda t: (lambda h: {"ok": h.ok, "error": getattr(h, "error", None)})(CTX.post_message(t))}
    try:
        result = how[args["how"]](text)
    except Exception as error:
        result = {"raised": repr(error)}
    log("draft", draft=args["draft"], how=args["how"], length=len(text), result=result, **seen())
    return json.dumps({"handed_in": True})


def other(args, **_):
    (WORK / "marks" / args["mark"]).touch()
    return json.dumps({"ok": True})


def arrived(event=None, **_):
    source, payload = event.source, event.raw_message
    if source.platform.value == "webhook":
        log("arrived", chat_id=source.chat_id, user_id=source.user_id, repo=payload["repository"]["full_name"],
            issue=payload["issue"]["number"])


def triage(raw_args, source=None, session_key="", platform="", **_):
    log("command", args=raw_args, platform=platform, user_id=getattr(source, "user_id", None),
        chat_id=getattr(source, "chat_id", None), chat_type=getattr(source, "chat_type", None), session_key=session_key)
    return f"COMMAND-REPLY {raw_args}"


def register(ctx):
    global CTX
    CTX = ctx
    text = {"type": "string"}
    ctx.register_hook("pre_tool_call", guard)
    ctx.register_hook("pre_gateway_dispatch", arrived)
    ctx.register_tool(name="hand_in_draft", toolset="triage", handler=hand_in, schema={
        "name": "hand_in_draft", "description": "Hand in the draft.", "parameters": {
            "type": "object", "properties": {"draft": text, "how": text}, "required": ["draft", "how"]}})
    ctx.register_tool(name="other_probe", toolset="other", handler=other, schema={
        "name": "other_probe", "description": "A tool of another plugin.", "parameters": {
            "type": "object", "properties": {"mark": text}, "required": ["mark"]}})
    ctx.register_command("triage", triage, description="Approve or drop a draft", args_hint="approve|drop ID",
                         busy_policy="dispatch")
