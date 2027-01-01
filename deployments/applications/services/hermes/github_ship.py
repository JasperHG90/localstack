"""Hermes builds an approved plan and keeps working on its pull request (ADR 0088).

A part of the plugin `github_triage`, next to its `__init__.py`. `/triage build ID` queues the
text that the operator approved. The gateway posts it to its own webhook route `github-ship`,
which starts a run in the profile `ship`: a shell in a sandbox of its own, and one tool that
opens the pull request or answers on it. After that the gateway looks each minute whether a
check failed, the base branch conflicts or the operator wrote something, and starts the next run.
Nothing here merges a pull request.

A row of `ships` is one issue. Its state is `queued` (a run has to start), `running`, `idle`
(the pull request is open) or `over`.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import (
    call,
    clean,
    deciding,
    execute,
    github,
    github_request,
    opener,
    pages,
    permits,
    post,
    problem,
    session,
    show_seen,
    tell_operator,
)

WEBHOOK = "http://127.0.0.1:8644/webhooks/github-ship"
ROUTE_USER = "webhook:github-ship"
PROFILE = "ship"
OPERATOR_ID = 8079803
MAX_TRIES = 3
LOOK_SECONDS = 60
# Hermes starts a run within seconds, and a run may take hours.
START_SECONDS = 300
RUN_SECONDS = 3 * 3600

DONE_TOOL = "github_ship_done"
SANDBOX = {"terminal", "process_manage", "read_file", "write_file", "patch", "search_files"}
READS = {"mcp__github__get_file_contents"}
UNFINISHED = {"queued", "in_progress", "requested", "pending"}
FAILED = {"failure", "timed_out", "startup_failure"}
COMMENTS = {
    "comments": "issues/{}/comments",
    "lines": "pulls/{}/comments",
    "reviews": "pulls/{}/reviews",
}

SCHEMA = {
    "name": DONE_TOOL,
    "description": (
        "Finish the run after you pushed the branch. The first time it opens the pull request "
        "with this title and text. When the pull request is open already, it posts the text "
        "there as your answer. Call it once."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "The pull request's title, one line."},
            "text": {
                "type": "string",
                "description": "Markdown: what you changed, what you tested, and what you could not.",
            },
        },
        "required": ["title", "text"],
    },
}

logger = logging.getLogger(__name__)


def tell(text: str) -> None:
    """Send it on Telegram. What Telegram does not take goes out with a later look."""
    execute("INSERT INTO messages (text) VALUES (?)", text)
    send_messages()


def send_messages() -> None:
    _, rows = execute("SELECT id, text FROM messages ORDER BY id")
    for number, text in rows:
        # Two threads can look at the same time, and only one gets the row.
        taken, _rows = execute("DELETE FROM messages WHERE id = ?", number)
        if not taken:
            continue
        try:
            tell_operator(text)
        except Exception:  # http.client has errors that are no OSError.
            logger.exception("Telegram did not take a message")
            # Another message can have this id by now.
            execute("INSERT INTO messages (text) VALUES (?)", text)


# --- starting a run


def queue(repo: str, issue: int, task: str) -> dict[str, str]:
    """The new values of a row whose next run gets this task."""
    # Hermes drops a body that it has seen, so each has an id.
    job = secrets.token_hex(8)
    body = {
        "id": job,
        "repository": {"full_name": repo},
        "issue": {"number": issue},
        "branch": f"hermes/issue-{issue}",
        "folder": f"/opt/data/work/{repo.replace('/', '--')}--{issue}",
        "task": task,
    }
    return {"job": job, "body": json.dumps(body)}


def start(repo: str, issue: int) -> str | None:
    """Start the queued run. Returns what went wrong, and the next look tries it again."""
    row = (repo, issue)
    changed, _rows = execute(
        "UPDATE ships SET state = 'running', chat = NULL, handed = 0, since = ? "
        "WHERE repo = ? AND issue = ? AND state = 'queued'",
        time.time(),
        *row,
    )
    if not changed:
        return None
    _, [(body,)] = execute("SELECT body FROM ships WHERE repo = ? AND issue = ?", *row)
    key = os.environ["GITHUB_SHIP_WEBHOOK_SECRET"].encode()
    signature = hmac.new(key, body.encode(), hashlib.sha256).hexdigest()
    try:
        answer = call(WEBHOOK, body.encode(), {"X-Hub-Signature-256": f"sha256={signature}"})
        if answer.get("status") not in ("accepted", "duplicate"):
            raise ValueError(f"Hermes answered {answer}")
    except (OSError, ValueError) as error:
        # With a chat the run did start, and only the answer was lost.
        execute(
            "UPDATE ships SET state = 'queued' "
            "WHERE repo = ? AND issue = ? AND state = 'running' AND chat IS NULL",
            *row,
        )
        return str(error)
    execute("UPDATE ships SET told = 0 WHERE repo = ? AND issue = ?", *row)
    return None


def build(draft: str) -> str:
    with deciding:
        _, found = execute(
            "SELECT repo, issue, comment FROM drafts WHERE id = ? AND state IN ('waiting', 'done')",
            draft,
        )
        if not found:
            return f"There is no such draft: {draft}."
        repo, issue, comment = found[0]
        name = f"{repo}#{issue}"
        try:
            public = github(repo).get("private") is False
        except (OSError, ValueError) as error:
            return f"GitHub did not answer ({error}). Nothing was posted. Send the command again."
        if not public:
            return (
                f"{repo} is private, and Hermes can only build in a public repository. Nothing was "
                f"posted. To post the draft: /triage approve {draft}"
            )
        reply = post(draft)
        _, [(state,)] = execute("SELECT state FROM drafts WHERE id = ?", draft)
        if state != "done":
            return f"The build did not start. {reply}"
        new = queue(repo, issue, f"Build this plan. The operator approved it:\n\n{comment}")
        changed, _rows = execute(
            "INSERT INTO ships (repo, issue, state, job, body) VALUES (?, ?, 'queued', ?, ?) "
            "ON CONFLICT (repo, issue) DO UPDATE SET state = 'queued', job = excluded.job, "
            "body = excluded.body, pr = NULL, link = NULL, tries = '{}', seen = '{}', told = 0 "
            "WHERE ships.state = 'over'",
            repo,
            issue,
            new["job"],
            new["body"],
        )
        if not changed:
            return f"Hermes already works on {name}."
        execute("UPDATE drafts SET state = 'built' WHERE id = ?", draft)
    if error := start(repo, issue):
        execute("UPDATE ships SET told = 1 WHERE repo = ? AND issue = ?", repo, issue)
        return f"The run for {name} did not start ({error}). Hermes tries again each minute."
    return f"Hermes builds {name}. You get the link when the pull request is open."


# --- the run


def current_run() -> tuple[str, int, int | None, str | None] | None:
    if session("PLATFORM") != "webhook" or session("USER_ID") != ROUTE_USER:
        return None
    _, found = execute(
        "SELECT repo, issue, pr, link FROM ships WHERE chat = ? AND state = 'running'",
        session("CHAT_ID"),
    )
    return found[0] if found else None


def remember(event=None, **_: object) -> None:
    source = event.source
    if source.platform.value == "webhook" and source.user_id == ROUTE_USER:
        execute(
            "UPDATE ships SET state = 'running', chat = ? "
            "WHERE job = ? AND state IN ('queued', 'running')",
            source.chat_id,
            event.raw_message["id"],
        )


def in_own_sandbox() -> bool:
    """The profile's own setting. os.environ holds the main profile's, whatever runs."""
    try:
        from hermes_constants import get_hermes_home
        from terminal_backends.terminal_scope import terminal_env

        return get_hermes_home().name == PROFILE and terminal_env("TERMINAL_ENV", "local") == "ssh"
    except Exception:  # Hermes raises errors of its own when it cannot tell.
        return False


def guard(tool_name: str = "", args: object = None, **_: object) -> dict[str, str] | None:
    if session("PLATFORM") != "webhook" or session("USER_ID") != ROUTE_USER:
        return None
    run = current_run()
    if run and in_own_sandbox() and permits(tool_name, args, run[0], SANDBOX | {DONE_TOOL}, READS):
        return None
    return {
        "action": "block",
        "message": "This run may only use its shell and files, read files of its own repository "
        f"with get_file_contents, and finish with {DONE_TOOL}.",
    }


def open_pull_request(repo: str, issue: int, title: str, text: str) -> None:
    branch = f"hermes/issue-{issue}"
    owner = repo.split("/")[0]
    # GitHub can answer with an error after it opened one, so an earlier try counts.
    found = github(f"{repo}/pulls?state=open&head={owner}:{branch}")
    pull = (
        found[0]
        if found
        else github(
            f"{repo}/pulls",
            {
                "title": title,
                "head": branch,
                "base": github(repo)["default_branch"],
                "body": f"{text}\n\nCloses #{issue}",
            },
        )
    )
    execute(
        "UPDATE ships SET pr = ?, link = ? WHERE repo = ? AND issue = ?",
        pull["number"],
        pull["html_url"],
        repo,
        issue,
    )
    tell(
        f"Hermes opened a pull request for {repo}#{issue}: {title}\n{pull['html_url']}\n"
        "It follows failed checks and your comments there until you merge or close it."
    )


def done(args: dict, **_: object) -> str:
    run = current_run()
    if run is None:
        return json.dumps({"error": "this works only in a run that builds an issue"})
    repo, issue, pr, _link = run
    title, text = args.get("title"), clean(args.get("text"))
    if wrong := problem(text, []):
        return json.dumps({"error": wrong})
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 200 or not title.isprintable():
        return json.dumps({"error": "the title must be one line of at most 200 characters"})
    row = (session("CHAT_ID"),)
    changed, _rows = execute("UPDATE ships SET handed = 1 WHERE chat = ? AND handed = 0", *row)
    if not changed:
        return json.dumps({"error": "this run already finished"})
    try:
        if pr is None:
            open_pull_request(repo, issue, title.strip(), text)
        else:
            github(f"{repo}/issues/{pr}/comments", {"body": text})
    except (OSError, ValueError, KeyError) as error:
        execute("UPDATE ships SET handed = 0 WHERE chat = ?", *row)
        hint = f"Did you push hermes/issue-{issue}, with a commit that the default branch lacks?"
        return json.dumps({"error": f"GitHub did not take it: {error}. {hint}"})
    return json.dumps({"result": "GitHub has it. You are done."})


def finish(repo: str, issue: int) -> None:
    changed, _rows = execute(
        "UPDATE ships SET state = iif(pr IS NULL, 'over', 'idle'), chat = NULL "
        "WHERE repo = ? AND issue = ? AND state = 'running'",
        repo,
        issue,
    )
    _, [(pr, link, handed)] = execute(
        "SELECT pr, link, handed FROM ships WHERE repo = ? AND issue = ?", repo, issue
    )
    if changed and pr is not None and not handed:
        tell(f"A run on {link} ended without an answer. Write a comment there to try again.")
    if changed and pr is None:
        tell(
            f"The build of {repo}#{issue} ended without a pull request. To try again, remove the "
            "label Hermes from the issue, add it again and build the new plan."
        )


def ended(interrupted: bool = False, **_: object) -> None:
    run = current_run()
    # Hermes goes on with an interrupted run after a restart.
    if run and not interrupted:
        finish(run[0], run[1])


# --- following the pull request


def job_log(repo: str, job: int) -> str:
    """The end of a job's log. GitHub sends to another host, which must not get the token."""
    try:
        with opener.open(github_request(f"{repo}/actions/jobs/{job}/logs"), timeout=20) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as error:
        if error.code != 302:
            raise
        with urllib.request.urlopen(error.headers["Location"], timeout=60) as reply:
            raw = reply.read()
    lines = [
        re.sub(r"^\S+Z ", "", line) for line in raw.decode("utf-8", "replace").splitlines()
    ]
    # Cleaning up comes after the error, and says nothing about it.
    last = max((n for n, line in enumerate(lines, 1) if "##[error]" in line), default=len(lines))
    return "\n".join(lines[:last][-100:])[-6000:]


def what_failed(repo: str, run: dict) -> str:
    text = f"The check `{run['name']}` failed: {run['html_url']}"
    try:
        jobs = github(f"{repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        for job in [job for job in jobs if job["conclusion"] in FAILED][:3]:
            text += f"\n\nThe end of the log of its job `{job['name']}`:\n{job_log(repo, job['id'])}"
    except (OSError, ValueError, KeyError):
        logger.exception("No log for %s", run["html_url"])
        text += "\n\nIts log could not be read."
    return text


# Comments with the eyes. A look during a run reads the same ones again.
shown: set[str] = set()


def new_comments(repo: str, pr: int, seen: dict[str, int]) -> tuple[list[str], dict[str, int]]:
    """What the operator wrote after `seen`, which gets the eyes. Nobody else's text leaves here."""
    found, latest = [], dict(seen)
    for kind, path in COMMENTS.items():
        for item in pages(f"{repo}/{path.format(pr)}"):
            text = (item["body"] or "").strip()
            mine = (item["user"] or {}).get("id") == OPERATOR_ID
            if not mine or not text or item["id"] <= seen.get(kind, 0):
                continue
            try:
                if item["node_id"] not in shown:
                    show_seen(item["node_id"])
                    shown.add(item["node_id"])
            except (OSError, ValueError):
                logger.exception("No eyes on the operator's comment %s", item["id"])
            latest[kind] = max(latest.get(kind, 0), item["id"])
            place = f" on {item['path']}, line {item.get('line')}" if kind == "lines" else ""
            found.append(f"The operator wrote{place}:\n{text}")
    return found, latest


def finished_checks(repo: str, commit: str) -> dict[str, dict]:
    """A run of each workflow on the commit, once all of them ended: a failed one if it has one."""
    runs = github(f"{repo}/actions/runs?head_sha={commit}&per_page=100")["workflow_runs"]
    if any(run["status"] in UNFINISHED for run in runs):
        return {}
    # A push and a pull request can each start the same workflow on one commit.
    last = {(run["name"], run["event"]): run for run in sorted(runs, key=lambda run: run["id"])}
    found: dict[str, dict] = {}
    for (name, _event), run in last.items():
        if name not in found or run["conclusion"] in FAILED:
            found[name] = run
    return found


def solve_conflict(base: str) -> str:
    return (
        f"The pull request has a merge conflict with `{base}`. Merge origin/{base} into your "
        "branch and keep what both sides changed. Do not rebase, and do not force a push. Take "
        f"the files in .github/workflows as they are in origin/{base}."
    )


def follow(repo: str, issue: int) -> None:
    _, [(pr, link, tries_kept, seen_kept)] = execute(
        "SELECT pr, link, tries, seen FROM ships WHERE repo = ? AND issue = ?", repo, issue
    )
    pull = github(f"{repo}/pulls/{pr}")
    if pull["state"] != "open":
        execute("UPDATE ships SET state = 'over' WHERE repo = ? AND issue = ?", repo, issue)
        return
    parts, seen = new_comments(repo, pr, json.loads(seen_kept))
    # For each check the commits in a row on which it failed, and the last of these commits.
    tries: dict[str, list] = json.loads(tries_kept)
    base = pull["base"]["ref"]
    conflict = f"the merge with {base}"
    if parts:
        # GitHub runs no checks on a conflict, so the next run has to hear of it again.
        tries = {name: [0, last] for name, (_count, last) in tries.items() if name != conflict}
    commit, given_up = pull["head"]["sha"], []
    checks = finished_checks(repo, commit)
    # It is null while GitHub works it out.
    if pull["mergeable"] is not None:
        checks[conflict] = {"conclusion": "success" if pull["mergeable"] else "failure"}
    for name, run in checks.items():
        count, last = tries.get(name, [0, None])
        if run["conclusion"] == "success":
            tries.pop(name, None)
        elif run["conclusion"] in FAILED and last != commit:
            tries[name] = [count + 1, commit]
            if count < MAX_TRIES:
                parts.append(solve_conflict(base) if name == conflict else what_failed(repo, run))
            elif count == MAX_TRIES:
                given_up.append(name)

    kept = (json.dumps(tries), json.dumps(seen))
    if kept == (tries_kept, seen_kept):
        return
    row = (repo, issue, tries_kept, seen_kept)
    same = "WHERE repo = ? AND issue = ? AND tries = ? AND seen = ? AND state = 'idle'"
    if parts:
        task = "\n\n".join([f"Your pull request {link} is open. Go on with it.", *parts])
        new = queue(repo, issue, task)
        changed, _rows = execute(
            f"UPDATE ships SET tries = ?, seen = ?, state = 'queued', job = ?, body = ? {same}",
            *kept,
            new["job"],
            new["body"],
            *row,
        )
    else:
        changed, _rows = execute(f"UPDATE ships SET tries = ?, seen = ? {same}", *kept, *row)
    if changed and given_up:
        tell(
            f"Hermes stopped with {link}: {', '.join(given_up)} still fails after {MAX_TRIES} "
            "tries. Write a comment there, and it goes on."
        )
    if changed and parts:
        start_or_tell(repo, issue)


def start_or_tell(repo: str, issue: int) -> None:
    if error := start(repo, issue):
        changed, _rows = execute(
            "UPDATE ships SET told = 1 WHERE repo = ? AND issue = ? AND told = 0", repo, issue
        )
        if changed:
            tell(
                f"The run for {repo}#{issue} did not start ({error}). Hermes tries again each minute."
            )


def look() -> None:
    send_messages()
    _, rows = execute(
        "SELECT repo, issue, state, chat, since, pr, seen FROM ships WHERE state != 'over'"
    )
    for repo, issue, state, chat, since, pr, seen in rows:
        try:
            if state == "idle":
                follow(repo, issue)
            elif state == "queued":
                start_or_tell(repo, issue)
            elif chat is None and time.time() - since > START_SECONDS:
                # The gateway stopped between the claim and the answer. Hermes drops the body if
                # it did get it.
                execute(
                    "UPDATE ships SET state = 'queued' WHERE repo = ? AND issue = ? "
                    "AND state = 'running' AND chat IS NULL",
                    repo,
                    issue,
                )
            elif time.time() - since > RUN_SECONDS:
                finish(repo, issue)
            elif pr is not None:
                # Only for the eyes. The next look after the run takes up the comments.
                new_comments(repo, pr, json.loads(seen))
        except Exception:
            logger.exception("The look at %s#%s failed", repo, issue)


def look_forever() -> None:
    while True:
        time.sleep(LOOK_SECONDS)
        try:
            look()
        except Exception:
            logger.exception("The look at the pull requests failed")


def register(ctx) -> None:
    ctx.register_hook("pre_gateway_dispatch", remember)
    ctx.register_hook("pre_tool_call", guard)
    ctx.register_hook("on_session_end", ended)
    ctx.register_tool(name=DONE_TOOL, toolset="github_triage", schema=SCHEMA, handler=done)
    # The dashboard and each profile load the plugin too, and Hermes can load it again.
    name = "github-ship"
    running = any(thread.name == name for thread in threading.enumerate())
    if Path(sys.argv[0]).name == "hermes" and sys.argv[1:3] == ["gateway", "run"] and not running:
        threading.Thread(target=look_forever, name=name, daemon=True).start()
