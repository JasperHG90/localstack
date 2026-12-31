"""Only a Telegram chat with the operator may use the tools of the `mac` MCP server (ADR 0081).

They read the operator's mail and messages. A list in `platform_toolsets` does not keep a cron
job out: any session with the `cronjob` tool can make a job that names the server. Hermes
refuses the call too when this hook fails or times out.

Before a shortcut runs, Hermes asks the operator (ADR 0082). Its question cuts the arguments at 600
characters, also shows ones the tool ignores, and masks what looks like a secret. So filler could
hide the shortcut's name, and `PASSWORD=` its input.
"""

import json

PREFIX = "mcp__mac__"
REFUSAL = {
    "action": "block",
    "message": "The tools for the Mac's apps work only in the operator's Telegram chat.",
}
SHORTCUT = f"{PREFIX}shortcuts_run"
QUESTION_CHARACTERS = 500
UNCLEAR = {
    "action": "block",
    "message": "shortcuts_run takes only `name` and `text`, as plain text of at most "
    f"{QUESTION_CHARACTERS} characters together, without anything that looks like a password or a phone number, so that "
    "the operator can read all of it.",
}


def readable(args: object) -> bool:
    """Whether the question to the operator shows all of this."""
    from agent.redact import redact_approval_display

    if not isinstance(args, dict) or not {"name"} <= set(args) <= {"name", "text"}:
        return False
    if not all(isinstance(value, str) for value in args.values()):
        return False
    # Invisible characters can turn the order of the text around.
    plain = all(char.isprintable() or char == "\n" for value in args.values() for char in value)
    written = json.dumps(args, sort_keys=True, ensure_ascii=False)
    shown = redact_approval_display(written, force=True)
    return plain and shown == written and len(written) <= QUESTION_CHARACTERS


def guard(tool_name: str = "", args: object = None, **_: object) -> dict[str, str] | None:
    from gateway.session_context import get_session_env

    # `tool_call` runs the tools its arguments name, in one of several shapes.
    asked = json.dumps(args, default=str) if tool_name == "tool_call" else tool_name
    if PREFIX not in asked:
        return None
    chat = get_session_env("HERMES_SESSION_PLATFORM", "")
    cron = get_session_env("HERMES_CRON_SESSION", "")
    if chat != "telegram" or cron:
        return REFUSAL
    return UNCLEAR if tool_name == SHORTCUT and not readable(args) else None


def register(ctx) -> None:
    ctx.register_hook("pre_tool_call", guard)
