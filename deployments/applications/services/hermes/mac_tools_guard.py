"""Only a Telegram chat with the operator may use the tools of the `mac` MCP server (ADR 0081).

They read the operator's mail and messages. A list in `platform_toolsets` does not keep a cron
job out: any session with the `cronjob` tool can make a job that names the server. Hermes
refuses the call too when this hook fails or times out.
"""

import json

PREFIX = "mcp__mac__"
REFUSAL = {
    "action": "block",
    "message": "The tools for the Mac's apps work only in the operator's Telegram chat.",
}


def guard(tool_name: str = "", args: object = None, **_: object) -> dict[str, str] | None:
    from gateway.session_context import get_session_env

    # `tool_call` runs the tools its arguments name, in one of several shapes.
    asked = json.dumps(args, default=str) if tool_name == "tool_call" else tool_name
    if PREFIX not in asked:
        return None
    chat = get_session_env("HERMES_SESSION_PLATFORM", "")
    cron = get_session_env("HERMES_CRON_SESSION", "")
    return None if chat == "telegram" and not cron else REFUSAL


def register(ctx) -> None:
    ctx.register_hook("pre_tool_call", guard)
