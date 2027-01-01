"""Triage of a GitHub issue that the operator gave the label `Hermes` (ADR 0085).

Anyone can write an issue, so its text may try to steer the model. The run that reads it can
only read the issue's own repository and hand in one draft. The repository and the issue come
from the event that GitHub signed. The draft goes to the operator's Telegram through the Bot
API: Hermes's own helper would put it in the chat's history as the operator's words. After
`Only post it`, code posts the kept text and no model runs. `Build it` also has Hermes build it
(`ship.py`). `/triage approve ID` and `/triage build ID` do the same.
"""

import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import urllib.request
from contextlib import closing
from pathlib import Path

GITHUB = "https://api.github.com"
TELEGRAM = "https://api.telegram.org"
ROUTE_USER = "webhook:github-triage"
MAX_COMMENT = 6000
# Telegram counts UTF-16 units.
MAX_MESSAGE = 4096

# Hermes gives the plugin the taps on buttons whose data starts with this.
PREFIX = "triage"
BUTTONS = {"build": "Build it", "approve": "Only post it", "drop": "Drop it"}
ONLY_OPERATOR = "Only the operator can decide on a draft, in their Telegram chat with Hermes."

DRAFT_TOOL = "github_triage_draft"
READS = {"mcp__github__get_issue", "mcp__github__list_issues", "mcp__github__get_file_contents"}
# Hermes offers the tools of plugins and MCP servers only through these and `tool_call`.
CATALOG = {"tool_search", "tool_describe"}
# The GitHub server pastes `path` and `branch` into the URL as they are.
SAFE_PATH = re.compile(r"[A-Za-z0-9 _.@+()/\[\]-]*")

SCHEMA = {
    "name": DRAFT_TOOL,
    "description": (
        "Hand in the triage of the issue: one comment and the labels to add. The operator reads "
        "it and decides whether it is posted. Call it once. Only labels that the repository has "
        "are taken; a wrong one returns the list."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "comment": {
                "type": "string",
                "description": f"Markdown, at most {MAX_COMMENT} characters.",
            },
            "labels": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["comment", "labels"],
    },
}

TABLES = """
CREATE TABLE IF NOT EXISTS runs (
  chat TEXT PRIMARY KEY, repo TEXT NOT NULL, issue INTEGER NOT NULL, closed INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS drafts (
  id TEXT PRIMARY KEY, repo TEXT NOT NULL, issue INTEGER NOT NULL,
  comment TEXT NOT NULL, labels TEXT NOT NULL, state TEXT DEFAULT 'waiting',
  since TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour'))
);
CREATE TABLE IF NOT EXISTS ships (
  repo TEXT NOT NULL, issue INTEGER NOT NULL, state TEXT NOT NULL, job TEXT, body TEXT,
  since REAL, chat TEXT, handed INTEGER DEFAULT 0, pr INTEGER, link TEXT,
  tries TEXT DEFAULT '{}', seen TEXT DEFAULT '{}', told INTEGER DEFAULT 0,
  PRIMARY KEY (repo, issue)
);
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, text TEXT NOT NULL);
"""

# Characters that show nothing although Python calls them printable. A text can hide in them.
BLANK = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    "\U000e0100-\U000e01ef]"
)

deciding = threading.RLock()
logger = logging.getLogger(__name__)


def execute(statement: str, *values: object) -> tuple[int, list]:
    """The number of changed rows, and the rows found."""
    path = Path(os.environ["HERMES_HOME"]) / "github_triage.db"
    with closing(sqlite3.connect(path, timeout=20)) as store, store:
        store.executescript(TABLES)
        cursor = store.execute(statement, values)
        return cursor.rowcount, cursor.fetchall()


def session(name: str) -> str:
    from gateway.session_context import get_session_env

    return get_session_env(f"HERMES_SESSION_{name}", "")


def in_own_profile() -> bool:
    """HERMES_HOME names the main profile, and Hermes puts another one in the context."""
    from hermes_constants import get_hermes_home

    return get_hermes_home().resolve() != Path(os.environ["HERMES_HOME"]).resolve()


def current_run() -> tuple[str, str, int] | None:
    """The chat, repository and issue number of the triage run that this code runs in."""
    if session("PLATFORM") != "webhook" or session("USER_ID") != ROUTE_USER:
        return None
    _, found = execute("SELECT chat, repo, issue FROM runs WHERE chat = ?", session("CHAT_ID"))
    return found[0] if found else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib follows a redirected POST with a GET, which posts nothing and looks like success."""

    def redirect_request(self, *_: object) -> None:
        return None


opener = urllib.request.build_opener(NoRedirect)


def call(url: str, body: dict | bytes | None = None, headers: dict | None = None):
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    sent = {"Content-Type": "application/json", "User-Agent": "hermes", **(headers or {})}
    with opener.open(urllib.request.Request(url, data, sent), timeout=20) as response:
        return json.load(response)


def github_request(path: str) -> urllib.request.Request:
    token = (Path(os.environ["NOMAD_ALLOC_DIR"]) / "data" / "github-token").read_text().strip()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    return urllib.request.Request(f"{GITHUB}/repos/{path}", headers=headers)


def github(path: str, body: dict | None = None):
    request = github_request(path)
    return call(request.full_url, body, dict(request.header_items()))


def show_seen(node: str) -> None:
    """Put the eyes on a comment or review. Doing it twice changes nothing."""
    # REST has no reactions on reviews.
    query = (
        "mutation($id: ID!) { addReaction(input: {subjectId: $id, content: EYES}) "
        "{ clientMutationId } }"
    )
    headers = dict(github_request("").header_items())
    answer = call(f"{GITHUB}/graphql", {"query": query, "variables": {"id": node}}, headers)
    if answer.get("errors"):
        raise ValueError(f"GitHub did not take the reaction: {answer['errors']}")


def pages(path: str) -> list[dict]:
    items: list[dict] = []
    page = 1
    while True:
        found = github(f"{path}?per_page=100&page={page}")
        items += found
        if len(found) < 100:
            return items
        page += 1


def tell_operator(text: str, buttons: list | None = None) -> None:
    pieces, size = [""], 0
    for char in text:
        width = 2 if ord(char) > 0xFFFF else 1
        if size + width > MAX_MESSAGE:
            pieces.append("")
            size = 0
        pieces[-1] += char
        size += width
    url = f"{TELEGRAM}/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage"
    for number, piece in enumerate(pieces, 1):
        # No parse mode: Markdown would hide where a link leads.
        message: dict = {"chat_id": os.environ["TELEGRAM_HOME_CHANNEL"], "text": piece}
        if buttons and number == len(pieces):
            message["reply_markup"] = {"inline_keyboard": buttons}
        answer = call(url, message | {"link_preview_options": {"is_disabled": True}})
        if answer.get("ok") is not True:
            raise OSError(f"Telegram refused the message: {answer.get('description')}")


# --- the run


def remember(event=None, **_: object) -> None:
    source = event.source
    if source.platform.value != "webhook" or source.user_id != ROUTE_USER:
        return
    issue = event.raw_message["issue"]["number"]
    repo = event.raw_message["repository"]["full_name"]
    # GitHub may send an event again: that must not open a run that already ended.
    execute(
        "INSERT OR IGNORE INTO runs (chat, repo, issue) VALUES (?, ?, ?)",
        source.chat_id,
        repo,
        issue,
    )


def wrapped(args: object) -> list[tuple[str, object]]:
    """The calls inside a `tool_call`, which Hermes takes in several shapes."""
    calls = args.get("calls", [args]) if isinstance(args, dict) else None
    # Hermes parses with strict=False too: models leave plain newlines in long texts.
    calls = json.loads(calls, strict=False) if isinstance(calls, str) else calls
    if not isinstance(calls, list) or not calls:
        raise ValueError("no calls")
    found = []
    for item in calls:
        inner = item.get("arguments")
        inner = json.loads(inner, strict=False) if isinstance(inner, str) else inner
        found.append((item["name"], inner))
    return found


def permits(tool: str, args: object, repo: str, own: set[str], reads: set[str]) -> bool:
    """Whether a run on this repository may make the call: `own` tools, and `reads` of GitHub."""
    if tool in CATALOG or tool in own:
        return True
    if tool == "tool_call":
        try:
            return all(
                name != "tool_call" and permits(name, inner, repo, own, reads)
                for name, inner in wrapped(args)
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return False
    if tool not in reads or not isinstance(args, dict):
        return False
    if f"{args.get('owner')}/{args.get('repo')}".lower() != repo.lower():
        return False
    for name in ("path", "branch"):
        text = args.get(name) or ""
        # `..` in the path would lead to another repository.
        if not isinstance(text, str) or not SAFE_PATH.fullmatch(text):
            return False
        if {".", ".."} & set(text.split("/")):
            return False
    return str(args.get("issue_number", 0)).isdecimal()


def allowed(tool: str, args: object) -> bool:
    run = current_run()
    return run is not None and permits(tool, args, run[1], {DRAFT_TOOL}, READS)


def guard(tool_name: str = "", args: object = None, **_: object) -> dict[str, str] | None:
    if session("PLATFORM") == "webhook" and session("USER_ID") == "webhook:github-ship":
        return None  # ship.py has a guard for it
    # A cron job or a chat can start a turn in the profiles of the plugin too, where Hermes
    # could run a shell on the Mac itself.
    limited = session("PLATFORM") == "webhook" or in_own_profile()
    if not limited or allowed(tool_name, args):
        return None
    return {
        "action": "block",
        "message": "This run may only read the issue's own repository with get_issue, "
        f"list_issues and get_file_contents, and hand in its draft with {DRAFT_TOOL}.",
    }


def clean(comment: object) -> object:
    """Without what is harmless but does not show: emoji variants and spaces at a line's end."""
    if not isinstance(comment, str):
        return comment
    return re.sub(r"[ \t]+$", "", comment.replace("\ufe0f", ""), flags=re.M).strip()


def problem(comment: object, labels: object) -> str | None:
    if not isinstance(comment, str) or not comment.strip():
        return "the comment is empty"
    if len(comment) > MAX_COMMENT:
        return f"the comment has {len(comment)} characters, and {MAX_COMMENT} is the maximum"
    # The operator could not see these, and some turn the order of the text around.
    hidden = {f"U+{ord(char):04X}" for char in comment if not char.isprintable() or BLANK.match(char)}
    hidden -= {"U+000A"}
    if hidden:
        return f"the comment has characters that do not show: {', '.join(sorted(hidden))}"
    if not isinstance(labels, list) or not all(isinstance(label, str) for label in labels):
        return "labels must be a list of names"
    return None


def repository_labels(repo: str) -> list[str]:
    return [label["name"] for label in pages(f"{repo}/labels")]


def hand_in(args: dict, **_: object) -> str:
    run = current_run()
    if run is None:
        return json.dumps({"error": "this works only in the triage of an issue"})
    chat, repo, issue = run
    comment, labels = clean(args.get("comment")), args.get("labels")
    if wrong := problem(comment, labels):
        return json.dumps({"error": wrong})
    changed, _rows = execute("UPDATE runs SET closed = 1 WHERE chat = ? AND closed = 0", chat)
    if not changed:
        return json.dumps({"error": "this run already handed in its draft"})
    draft = secrets.token_hex(4)
    try:
        known = repository_labels(repo)
        if unknown := [label for label in labels if label not in known]:
            raise ValueError(f"the repository has no label {unknown}, only {known}")
        execute(
            "INSERT INTO drafts (id, repo, issue, comment, labels) VALUES (?, ?, ?, ?, ?)",
            draft,
            repo,
            issue,
            comment,
            json.dumps(labels),
        )
        tell_operator(
            f"Triage of {repo}#{issue}, draft {draft}\n"
            f"https://github.com/{repo}/issues/{issue}\n"
            f"Labels to add: {', '.join(labels) or 'none'}\n"
            "The buttons are at the end. Without them: "
            f"/triage build {draft}, /triage approve {draft} or /triage drop {draft}\n\n"
            f"Comment:\n{comment}",
            keyboard(draft, "waiting"),
        )
    except (OSError, ValueError) as error:
        execute("DELETE FROM drafts WHERE id = ?", draft)
        execute("UPDATE runs SET closed = 0 WHERE chat = ?", chat)
        return json.dumps({"error": f"the draft was not handed in: {error}"})
    return json.dumps({"result": "The operator has the draft. You are done."})


def ended(**_: object) -> None:
    run = current_run()
    if run is None:
        return
    chat, repo, issue = run
    changed, _rows = execute("UPDATE runs SET closed = 1 WHERE chat = ? AND closed = 0", chat)
    if changed:
        tell_operator(
            f"The triage of {repo}#{issue} ended without a draft. To try again, remove the label "
            "Hermes from the issue and add it again."
        )


# --- the operator's decision


def is_posted(repo: str, issue: int, comment: str, since: str) -> bool:
    found = github(f"{repo}/issues/{issue}/comments?per_page=100&since={since}")
    return any((item["body"] or "").replace("\r\n", "\n").strip() == comment for item in found)


def post(draft: str) -> str:
    with deciding:
        _, found = execute(
            "SELECT repo, issue, comment, labels, since FROM drafts "
            "WHERE id = ? AND state = 'waiting'",
            draft,
        )
        if not found:
            return f"There is no such draft: {draft}."
        repo, issue, comment, labels, since = found[0]
        target, names, failed = f"{repo}/issues/{issue}", json.loads(labels), []
        try:
            # GitHub can answer with an error after it took the comment, so an earlier try counts.
            if not is_posted(repo, issue, comment, since):
                github(f"{target}/comments", {"body": comment})
        except (OSError, ValueError) as error:
            failed.append(f"No confirmation for the comment ({error}).")
        try:
            if names:
                github(f"{target}/labels", {"labels": names})
        except (OSError, ValueError) as error:
            failed.append(f"No confirmation for the labels ({error}).")
        link = f"https://github.com/{target}"
        if failed:
            again = f"To send what is missing: /triage approve {draft}"
            return f"Draft {draft} was not fully posted. {' '.join(failed)} {again}\n{link}"
        execute("UPDATE drafts SET state = 'done' WHERE id = ?", draft)
        return f"Posted draft {draft}: {link}"


def drop(draft: str) -> str:
    with deciding:
        changed, _rows = execute(
            "UPDATE drafts SET state = 'dropped' WHERE id = ? AND state = 'waiting'", draft
        )
    return f"Dropped draft {draft}." if changed else f"There is no such draft: {draft}."


def is_operator(platform: object, sender: object, chat: object) -> bool:
    return (
        platform == "telegram" and str(sender) == str(chat) == os.environ["TELEGRAM_HOME_CHANNEL"]
    )


def decide(raw_args: str, source=None, **_: object) -> str:
    platform = getattr(getattr(source, "platform", None), "value", None)
    if not is_operator(
        platform, getattr(source, "user_id", None), getattr(source, "chat_id", None)
    ):
        return ONLY_OPERATOR
    match raw_args.split():
        case ["approve", draft]:
            return post(draft)
        case ["build", draft]:
            from . import ship

            return ship.build(draft)
        case ["drop", draft]:
            return drop(draft)
    return "Use /triage approve ID, /triage build ID or /triage drop ID."


def keyboard(draft: str, state: str) -> list:
    """What is left to decide. A posted plan can still be built."""
    left = {"waiting": ("build", "approve", "drop"), "done": ("build",)}.get(state, ())
    return [[{"text": BUTTONS[name], "callback_data": f"{PREFIX}:{name}:{draft}"}] for name in left]


def draft_state(draft: str) -> str:
    _, found = execute("SELECT state FROM drafts WHERE id = ?", draft)
    return found[0][0] if found else ""


def pressed(tap) -> str:
    if not is_operator(tap.platform, tap.user_id, tap.chat_id):
        return ONLY_OPERATOR
    from . import ship

    name, _, draft = tap.payload.partition(":")
    act = {"build": ship.build, "approve": post, "drop": drop}[name]
    data, said = f"{PREFIX}:{tap.payload}", None
    with deciding:
        offered = [button["callback_data"] for [button] in keyboard(draft, draft_state(draft))]
        if data in offered:
            said = act(draft)
        state = draft_state(draft)
    if said is not None:
        # Telegram shows the answer to a tap for a moment only, and not at all when it comes late.
        ship.tell(said)
    if state != "waiting":
        message = {"chat_id": tap.chat_id, "message_id": int(tap.message_id)}
        message["reply_markup"] = {"inline_keyboard": keyboard(draft, state)}
        token = os.environ["TELEGRAM_BOT_TOKEN"]
        try:
            call(f"{TELEGRAM}/bot{token}/editMessageReplyMarkup", message)
        except Exception:
            logger.exception("The buttons of draft %s were not changed", draft)
    return "This was decided before." if said is None else said[:200]


def register(ctx) -> None:
    from . import ship

    ship.register(ctx)
    ctx.register_hook("pre_gateway_dispatch", remember)
    ctx.register_hook("pre_tool_call", guard)
    ctx.register_hook("on_session_end", ended)
    ctx.register_tool(name=DRAFT_TOOL, toolset="github_triage", schema=SCHEMA, handler=hand_in)
    ctx.register_sdk_button(PREFIX, pressed)
    ctx.register_command(
        "triage",
        decide,
        description="Post, build or drop Hermes's plan for a GitHub issue",
        args_hint="approve|build|drop ID",
        busy_policy="dispatch",
    )
