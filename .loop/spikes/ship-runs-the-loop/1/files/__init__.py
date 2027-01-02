"""Records what Hermes tells a plugin about a tool call, the end of a turn, and a child's start and stop."""
import json, os, pathlib, sqlite3, time

WORK = pathlib.Path(os.environ["SPIKE_WORK"])


def row(event, **more):
    from agent.delegation_context import is_delegated_child_context
    from gateway.session_context import get_session_env
    from hermes_constants import get_hermes_home

    out = {"t": time.time(), "event": event, "profile": get_hermes_home().name, "is_child": is_delegated_child_context()}
    out |= {k: get_session_env(f"HERMES_SESSION_{k.upper()}", "") for k in ("platform", "user_id", "chat_id")}
    with sqlite3.connect(WORK / "home/github_triage.db", timeout=20) as db:
        out["row"] = db.execute("SELECT state FROM ships").fetchone()[0]
    with open(WORK / "events.jsonl", "a") as f:
        f.write(json.dumps({**out, **more}, default=str) + "\n")


def tool(tool_name="", args=None, **kw):
    row("tool", tool=tool_name, args=args, **{k: kw.get(k) for k in ("session_id", "task_id", "conversation_id")})


def end(**kw):
    row("end", **{k: kw.get(k) for k in ("session_id", "task_id", "conversation_id", "interrupted", "completed")}, kw_platform=kw.get("platform"))


def register(ctx):
    ctx.register_hook("pre_tool_call", tool)
    ctx.register_hook("on_session_end", end)
    ctx.register_hook("subagent_start", lambda **kw: row("start", child_session=kw.get("child_session_id")))
    ctx.register_hook("subagent_stop", lambda **kw: row("stop", child_session=kw.get("child_session_id")))
