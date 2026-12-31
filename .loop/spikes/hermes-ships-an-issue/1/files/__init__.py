"""Records what a pre_tool_call hook can read about the terminal, and refuses a non-ssh one when asked."""
import json, os, pathlib, time

WORK = pathlib.Path(os.environ["SPIKE_WORK"])


def guard(tool_name="", args=None, task_id="", **_):
    from gateway.session_context import get_session_env
    from hermes_constants import get_hermes_home
    from terminal_backends.terminal_scope import terminal_env
    import tools.terminal_tool as tt

    row = {"t": time.time(), "tool": tool_name, "home": get_hermes_home().name, "process_env": os.environ.get("TERMINAL_ENV"),
           "platform": get_session_env("HERMES_SESSION_PLATFORM", ""), "session": get_session_env("HERMES_SESSION_KEY", "")}
    try:
        row["backend"], row["host"] = terminal_env("TERMINAL_ENV", "local"), terminal_env("TERMINAL_SSH_HOST")
        row["cache_key"], row["planned"] = tt._resolve_container_task_id(task_id), sorted(tt._planned_backends(task_id))
    except Exception as error:
        row["error"] = f"{type(error).__name__}: {error}"
    row["blocked"] = (WORK / "guard").exists() and row.get("backend") != "ssh"
    with open(WORK / "hook.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    if row["blocked"]:
        return {"action": "block", "message": "refused: this turn has no sandbox"}


def register(ctx):
    ctx.register_hook("pre_tool_call", guard)
