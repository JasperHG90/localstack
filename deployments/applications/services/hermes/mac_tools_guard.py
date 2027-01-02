"""Who may use the tools of the `mac` MCP server: a turn that the operator's message in their Telegram chat
started (ADR 0081), and a scheduled job that can do nothing else (ADR 0090).

They read the operator's mail and messages. A list in `platform_toolsets` does not keep a cron
job out: any session with the `cronjob` tool can make a job that names the server. Hermes
refuses the call too when this hook fails or times out.

Before a shortcut runs, Hermes asks the operator (ADR 0082). Its question cuts the arguments at 600
characters, also shows ones the tool ignores, and masks what looks like a secret. So filler could
hide the shortcut's name, and `PASSWORD=` its input.

Hermes also starts turns in that chat by itself: for `/loop`, later rounds of `/goal`, a finished process or
delegated work. Text from outside can steer those, so they are not the operator's. Work that the operator's
turn delegated stays the operator's, so no other turn in the chat may send it text with `steer`.

`market_add_file` of the plugin market-desk reads any document on the Mac, outside the sandbox that the
model's own file tools work in (ADR 0066). So no session may call it.

The AI traces hold what every agent was asked. So only the operator's own turn asks the trace analyst about
them (ADR 0094).

Nothing else with a terminal may get what the Mac's apps say from another session either. So only the
operator's own turn searches earlier sessions: a job can also have its answer delivered to another chat of
Hermes, whose model then runs as no job. And no job takes the answer of a job that reads the Mac.
"""

import json
import os
import re
import threading

PREFIX = "mcp__mac__"
NEW_MESSAGE = "Ask the operator to send a new message in their Telegram chat."
MAC_TOOLSETS = {"mac", "mcp-mac"}
# MCP adds tools of its own, such as read_resource, so these are exact names.
JOB_MAY_CALL = {
    PREFIX + name
    for name in (
        "events",
        "reminders",
        "mail_search",
        "mail_read",
        "messages_chats",
        "messages_read",
        "whatsapp_chats",
        "whatsapp_read",
        "signal_chats",
        "signal_read",
        "telegram_chats",
        "telegram_read",
        "voice_memos_search",
        "voice_memos_read",
    )
}
# Each answer is at most 30,000 characters (MacTools). Above 200,000 in one round, Hermes writes the
# largest to a file in the sandbox, where other jobs have a terminal.
CALLS_A_ROUND = 6
# What a job can do and where its answer goes. Hermes keeps the tools a run started with.
FIXED = (
    "enabled_toolsets",
    "deliver",
    "failure_deliver",
    "context_from",
    "script",
    "monitor_script",
    "monitor_url",
    "attach_to_session",
    "prompt",
    "skills",
)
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


def refused(why: str) -> dict[str, str]:
    return {"action": "block", "message": why}


def turn_problem() -> str | None:
    """Why this turn is not one that the operator's message started."""
    try:
        # Private code of Hermes 1.1.2. Its public `turn_origin()` says nothing about `/loop`, `/goal` and plugins.
        from gateway.session_context import _SESSION_TURN_EVENT

        event = _SESSION_TURN_EVENT.get()
        marks = (event.internal, event.inherit_channel_pin)
    except Exception:  # noqa: BLE001
        return f"Hermes did not say who started this turn. {NEW_MESSAGE}"
    return None if marks == (False, False) else f"Hermes started this turn by itself. {NEW_MESSAGE}"


def steers(tool: str, args: object, asked: str) -> bool:
    """Whether the call sends text to delegated work that is running."""
    if tool == "delegate_task" and isinstance(args, dict):
        return str(args.get("action") or "").strip().lower() == "steer"
    return "delegate_task" in asked and "steer" in asked.lower()


def reads_mac(toolsets: object) -> bool:
    return bool(MAC_TOOLSETS & {str(name).strip() for name in toolsets or []})


def sources(job: dict) -> list[str]:
    found = job.get("context_from") or []
    return [found] if isinstance(found, str) else [str(ref) for ref in found]


def read_by_another(job: dict, jobs: list[dict]) -> bool:
    return any(job["id"] in sources(other) for other in jobs if other["id"] != job["id"])


def job_problem(ctx) -> str | None:
    """Why the scheduled job that runs now may not read the Mac."""
    from cron.jobs import get_job, load_jobs

    # Private code of Hermes 1.1.2, and the only place with the record the run began with. When an
    # update moves it, this raises and the job is refused.
    from gateway.session_cron import _local_cron_policy, current_execution

    run, owner = ctx.current_cron_execution(), current_execution()
    if run is None or owner is None or owner[2] != run.job_id:
        return "no scheduled run was found"
    policy = _local_cron_policy(owner[0], owner[0].sessions[owner[1]].source)
    began, stored = json.loads(policy.request_json)["cron_job"], get_job(run.job_id)
    if stored is None or any(began.get(key) != stored.get(key) for key in FIXED):
        return "the job changed after its run began"
    if began.get("enabled_toolsets") != ["mac"]:
        return "the job has other tools than `mac`"
    if any(began.get(key) for key in ("context_from", "script", "monitor_script", "monitor_url")):
        return "the job takes text from elsewhere"
    telegram = {"telegram", f"telegram:{os.environ['TELEGRAM_HOME_CHANNEL']}"}
    if began.get("attach_to_session") or began.get("deliver") not in telegram:
        return "the job's answer does not go only to the operator's Telegram"
    if began.get("failure_deliver") not in {None, "", "local", *telegram}:
        return "the job's failures do not go only to the operator's Telegram"
    if read_by_another(stored, load_jobs()):
        return "another job reads this job's answer"
    return None


class Rounds:
    """Counts a job's calls in its current round."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latest: dict[str, tuple[str, int]] = {}

    def full(self, job: str, request: str) -> bool:
        with self.lock:
            last, calls = self.latest.get(job, ("", 0))
            calls = calls + 1 if last == request else 1
            self.latest[job] = (request, calls)
            return calls > CALLS_A_ROUND


def job_reads(ctx, rounds: Rounds, tool: str, asked: str, request: str) -> dict[str, str] | None:
    if not set(re.findall(rf"{PREFIX}\w*", asked)) <= JOB_MAY_CALL:
        return refused("A scheduled job may only call the Mac's reading tools.")
    try:
        why = job_problem(ctx)
    except Exception as error:  # noqa: BLE001
        why = f"its record cannot be read ({type(error).__name__})"
    if why:
        return refused(f"This scheduled job may not read the Mac: {why}.")
    # Hermes runs the hook again for each tool inside a `tool_call`.
    if tool != "tool_call" and rounds.full(ctx.current_cron_execution().job_id, request):
        return refused(f"At most {CALLS_A_ROUND} calls to the Mac at once. Ask again in the next round.")
    return None


def job_change(raw: object, stranger: str | None) -> dict[str, str] | None:
    """A call of `cronjob_manage` that would let another job have what the Mac's apps say."""
    from cron.jobs import load_jobs, resolve_job_ref
    from tools.arg_coercion import coerce_tool_args

    # Hermes repairs the arguments only after this hook.
    args = coerce_tool_args("cronjob_manage", json.loads(json.dumps(raw or {})))
    action = str(args.get("action") or "").strip().lower()
    if action == "list":
        return None
    target = resolve_job_ref(str(args.get("job_id") or "")) if action != "create" else None
    if target and reads_mac(target.get("enabled_toolsets")):
        if stranger:
            return refused(f"Only the operator changes or runs a job that reads the Mac. {stranger}")
        if args.get("context_from") or args.get("continuity"):
            return refused("A job that reads the Mac takes no job's answer, also not its own.")
    for ref in sources(args):
        source = resolve_job_ref(ref.strip())
        if source and reads_mac(source.get("enabled_toolsets")):
            return refused("No job may take the answer of a job that reads the Mac.")
    if target and reads_mac(args.get("enabled_toolsets")) and read_by_another(target, load_jobs()):
        return refused("Another job takes this job's answer, so it may not read the Mac.")
    return None


def guard(
    ctx, rounds: Rounds, tool_name: str = "", args: object = None, api_request_id: str = "", **_: object
) -> dict[str, str] | None:
    from gateway.session_context import get_session_env

    # `tool_call` runs the tools its arguments name, in one of several shapes.
    asked = json.dumps(args, default=str) if tool_name == "tool_call" else tool_name
    if "market_add_file" in asked:
        return refused("Only the operator adds a file, on the Market Desk page in Hermes Desktop.")
    cron = get_session_env("HERMES_CRON_SESSION", "")
    chat = get_session_env("HERMES_SESSION_PLATFORM", "") == "telegram" and not cron
    stranger = turn_problem() if chat else "This is not the operator's Telegram chat."
    if "session_search" in asked and stranger:
        return refused(f"Only the operator searches earlier sessions. {stranger}")
    if "ask_analyst" in asked and stranger:
        return refused(f"Only the operator asks the trace analyst. {stranger}")
    if chat and stranger and steers(tool_name, args, asked):
        return refused(f"Only the operator sends text to delegated work. {stranger}")
    if tool_name == "cronjob_manage":
        return job_change(args, stranger)
    if PREFIX not in asked:
        return None
    if cron:
        return job_reads(ctx, rounds, tool_name, asked, str(api_request_id or ""))
    if stranger:
        return refused(f"Only the operator uses the tools for the Mac's apps. {stranger}")
    return UNCLEAR if tool_name == SHORTCUT and not readable(args) else None


def register(ctx) -> None:
    rounds = Rounds()
    ctx.register_hook("pre_tool_call", lambda **call: guard(ctx, rounds, **call))
