"""The label `Hermes` on a GitHub issue: the public path, the run that may only read, the draft
on Telegram and the operator's decision (ADR 0085).

GitHub, Telegram and Hermes are made up here. The real Hermes and the real Funnel code were
tried in spikes hermes-triages-github-issues/1 to 3.
"""

import importlib.util
import json
import re
import subprocess
import sys
import threading
import types
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import jinja2
import pytest
import yaml
from packaging.version import InvalidVersion, Version

from tests.test_agentgateway import APPS, REPO_ROOT, SERVICES, _block, _gateway
from tests.test_hermes_on_macbook import run_config_step
from tests.test_maintainer_report import DIAGNOSIS, PATH, TRACES, _start_script, _webhook

PLUGIN = SERVICES / "hermes" / "github_triage.py"
SECRET = "GITHUB_TRIAGE_WEBHOOK_SECRET"
REPORTS = {path.rsplit("/", 1)[1] for path in (PATH, DIAGNOSIS, TRACES)}
OPERATOR = "4242"
PAGES = REPO_ROOT / "docs"


# --- the route and its secret


def triage() -> tuple[str, dict[str, Any]]:
    [(name, route)] = [r for r in _webhook()["extra"]["routes"].items() if r[0] not in REPORTS]
    return name, route


def triage_path() -> str:
    return f"/webhooks/{triage()[0]}"


def test_the_route_takes_only_the_operators_label() -> None:
    extra = _webhook()["extra"]
    assert set(extra["routes"]) == REPORTS | {triage()[0]}
    assert extra["rate_limit"] > 30
    _, route = triage()
    assert route["signature"] == "github"
    assert route["events"] == ["issues"]
    wanted: list[dict[str, Any]] = [
        {"field": "action", "equals": "labeled"},
        {"field": "label.name", "equals": "Hermes"},
        {"field": "sender.login", "equals": "JasperHG90"},
        {"field": "issue.number", "exists": True},
    ]
    assert sorted(route["filters"], key=str) == sorted(wanted, key=str)


def test_the_route_has_a_secret_of_its_own() -> None:
    routes = _webhook()["extra"]["routes"]
    assert triage()[1]["secret"] == f"$$${{env:{SECRET}}}"
    assert [r.get("secret") for r in routes.values()].count(f"$$${{env:{SECRET}}}") == 1

    secrets = (APPS / "secrets.tf").read_text()
    assert "byte_length = 32" in _block(secrets, 'resource "random_id" "github_triage" {')
    source = "random_id.github_triage.b64_url"
    stored = _block(secrets, 'resource "vault_kv_secret_v2" "hermes_github_triage" {')
    assert source in stored
    assert secrets.count(source) == 1

    job = (SERVICES / "hermes.hcl").read_text()
    read = '{{- with secret "${github_triage_secret}" }}'
    assert job.count(f"{read}\n{SECRET}={{{{ .Data.data.secret }}}}\n") == 1
    given = re.search(r"github_triage_secret\s+= (.*)", (APPS / "services.tf").read_text())
    assert given and given[1] == "vault_kv_secret_v2.hermes_github_triage.path"


def test_hermes_does_not_start_without_the_triage_secret(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    token = tmp_path / "token"
    token.write_text("x")
    body = _start_script().replace("${github_token_file}", str(token))
    script = tmp_path / "start.sh"
    script.write_text(
        body.replace("${hermes_install}", str(tmp_path)).replace("/opt/data", str(tmp_path))
    )
    for name, line in {"hermes": 'echo "started: $*"', "python": ":"}.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{line}\n")
        (tmp_path / name).chmod(0o755)

    def start(**env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(script)],
            env={
                "PATH": f"{tmp_path}:/usr/bin:/bin",
                "DIAGNOSIS_WEBHOOK_SECRET": "a-Real",
                "TRACES_WEBHOOK_SECRET": "a-Real",
                **env,
            },
            capture_output=True,
            text=True,
            timeout=30,
        )

    for env in ({}, {SECRET: ""}, {SECRET: f"${{env:{SECRET}}}"}):
        refused = start(**env)
        assert refused.returncode != 0, env
        assert "started" not in refused.stdout
        assert SECRET in refused.stderr
    started = start(**{SECRET: "a-Real_value"})
    assert (started.returncode, started.stdout) == (0, "started: gateway run\n"), started.stderr


def test_the_run_starts_without_the_issues_text() -> None:
    _, route = triage()
    found = set(re.findall(r"\{([\w.]+)\}", route["prompt"]))
    assert found == {"repository.full_name", "issue.number"}
    assert route["toolsets"] == ["github", "github_triage"]
    assert not route.get("deliver_only") and not route.get("mirror_to_session")
    assert route["deliver"] == "log"


# --- the public path


def test_the_gateway_passes_on_one_exact_path_for_post(tmp_path: Path) -> None:
    backend = {"host": f"127.0.0.1:{_webhook()['extra']['port']}"}
    routes = [r for r in _gateway(tmp_path)["routes"] if backend in r["backends"]]
    assert [m for r in routes for m in r["matches"]] == [
        {"path": {"exact": path}} for path in (PATH, DIAGNOSIS, TRACES, triage_path())
    ]
    assert routes[-1]["policies"] == {
        "authorization": {"rules": [{"require": 'request.method == "POST"'}]}
    }


def tailscale_tasks() -> list[dict[str, Any]]:
    role = REPO_ROOT / "bootstrap" / "roles" / "tailscale" / "tasks" / "main.yml"
    loaded: list[dict[str, Any]] = yaml.safe_load(role.read_text())
    return loaded


def command(task: dict[str, Any]) -> str:
    for module in ("ansible.builtin.command", "ansible.builtin.shell"):
        if module in task:
            return " ".join(str(task[module]["cmd"]).split())
    return ""


def funnel_at() -> int:
    [index] = [
        i for i, t in enumerate(tailscale_tasks()) if re.search(r"tailscale funnel", command(t))
    ]
    return index


def test_funnel_publishes_only_the_triage_path() -> None:
    plays = yaml.safe_load(
        (REPO_ROOT / "bootstrap" / "playbooks" / "configure_tailscale.yml").read_text()
    )
    with_role = [p for p in plays if any(r["role"] == "tailscale" for r in p.get("roles", []))]
    assert [p["hosts"] for p in with_role] == ["manager"]
    assert "funnel" not in json.dumps([p for p in plays if p not in with_role])
    [role] = with_role[0]["roles"]

    tasks = tailscale_tasks()
    assert not any("tailscale serve" in command(t) for t in tasks)
    task = tasks[funnel_at()]
    assert task["when"] == "tailscale_funnel_path is defined"
    run = jinja2.Template(command(task), undefined=jinja2.StrictUndefined).render(role["vars"])
    path = triage_path()
    assert run.split()[2:] == [
        *("tailscale", "funnel", "--bg", "--https=8443", f"--set-path={path}"),
        f"http://192.168.2.50:8090{path}",
    ]


def is_version(found: str, wanted: str, operator: str) -> bool:
    """Ansible's `version` test, for the one operator that the role uses."""
    assert operator == ">="
    try:
        return Version(found) >= Version(wanted)
    except InvalidVersion:
        return False


def test_funnel_stays_off_on_an_unsafe_tailscale() -> None:
    tasks, funnel = tailscale_tasks(), funnel_at()
    read, check = tasks[funnel - 2], tasks[funnel - 1]
    assert command(read) == "tailscale version" and read["register"] == "tailscale_version"
    assert read["when"] == check["when"] == tasks[funnel]["when"]
    assert not {"ignore_errors", "failed_when"} & (read.keys() | check.keys())
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.tests["version"] = is_version
    allows = env.compile_expression(check["ansible.builtin.assert"]["that"])

    def passes(version: str) -> bool:
        lines = [version, "  tailscale commit: abc"] if version else []
        return bool(allows(tailscale_version={"stdout_lines": lines}))

    for version in ("1.94.2", "1.98.8", "1.100.0", "1.100.1", "", "unknown"):
        assert not passes(version), version
    for version in ("1.98.9", "1.98.10", "1.102.0", "1.106.6", "1.110.0"):
        assert passes(version), version


# --- the plugin


def test_the_plugin_is_installed_and_enabled(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    installed = data / "plugins" / "github_triage"
    assert (installed / "__init__.py").read_text().strip() == PLUGIN.read_text().strip()
    assert yaml.safe_load((installed / "plugin.yaml").read_text())["name"] == "github_triage"
    plugins = yaml.safe_load((data / "config.yaml").read_text())["plugins"]
    assert "github_triage" in plugins["enabled"]
    assert "github_triage" not in plugins["disabled"]


def test_the_triage_runs_in_a_profile_that_knows_nothing_of_the_operator(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    main = yaml.safe_load((data / "config.yaml").read_text())
    [route] = main["gateway"]["profile_routes"]
    assert main["gateway"]["multiplex_profiles"] is True
    assert route.pop("name")
    user = f"webhook:{triage()[0]}"
    assert route == {"platform": "webhook", "user_id": user, "profile": "triage"}

    home = data / "profiles" / "triage"
    own = yaml.safe_load((home / "config.yaml").read_text())
    assert own["memory"] == {"memory_enabled": False, "user_profile_enabled": False}
    assert own["plugins"]["enabled"] == ["github_triage"]
    dangerous = {"terminal", "file", "code_execution", "web", "skills", "delegation", "cronjob"}
    assert dangerous <= set(own["agent"]["disabled_toolsets"])
    assert own["mcp_servers"] == {"github": main["mcp_servers"]["github"]}
    assert "gateway" not in own and "telegram" not in own
    for key in ("model", "fallback_model"):
        assert own[key] == main[key]

    lines = (home / ".env").read_text().splitlines()
    assert [line.split("=")[0] for line in lines] == ["AGENTGATEWAY_API_KEY", "NOMAD_ALLOC_DIR"]
    plugins = sorted(p.name for p in (home / "plugins").iterdir())
    assert plugins == ["github_triage", "model-providers"]
    assert not (home / "SOUL.md").exists() and not (home / "memories").exists()


class Lab:
    """The plugin in a made-up Hermes, with a made-up GitHub and Telegram."""

    def __init__(self, folder: Path, address: str) -> None:
        self.folder, self.address, self.home = folder, address, folder
        self.current = threading.local()
        self.told: list[dict[str, Any]] = []
        self.github: list[tuple[str, str, Any]] = []
        self.comments: list[str] = []
        self.refuse: set[str] = set()
        self.refusal = 500
        self.takes_before_it_refuses = False
        self.telegram_works = True
        self.labels = [f"label-{n}" for n in range(100)] + ["bug", "docs"]
        self.load()

    def load(self) -> None:
        """What a restart of Hermes does."""
        spec = importlib.util.spec_from_file_location("github_triage", PLUGIN)
        assert spec and spec.loader
        self.plugin = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.plugin)
        vars(self.plugin).update(GITHUB=self.address, TELEGRAM=self.address)
        self.hooks: dict[str, Any] = {}
        self.tools: dict[str, Any] = {}
        self.commands: dict[str, Any] = {}
        self.plugin.register(
            types.SimpleNamespace(
                register_hook=self.hooks.__setitem__,
                register_tool=lambda **tool: self.tools.__setitem__(tool["name"], tool),
                register_command=lambda name, handler, **_: self.commands.__setitem__(
                    name, handler
                ),
            )
        )

    def session(self, platform: str, user: str = "", chat: str = "") -> None:
        self.current.values = {"PLATFORM": platform, "USER_ID": user, "CHAT_ID": chat}

    def run(self, chat: str = "run-1", repo: str = "octo/demo", issue: int = 7) -> None:
        """GitHub's event arrives, and the session is that of its run."""
        user = f"webhook:{triage()[0]}"
        source = types.SimpleNamespace(
            platform=types.SimpleNamespace(value="webhook"), user_id=user, chat_id=chat
        )
        payload = {"issue": {"number": issue}, "repository": {"full_name": repo}}
        event = types.SimpleNamespace(source=source, raw_message=payload)
        self.hooks["pre_gateway_dispatch"](event=event, gateway=None, session_store=None)
        self.session("webhook", user, chat)

    def blocks(self, tool: str, args: Any = None) -> bool:
        answer = self.hooks["pre_tool_call"](tool_name=tool, args=args or {}, session_id="s")
        assert answer is None or answer["action"] == "block"
        return answer is not None

    def hand_in(self, comment: str = "Fine.", labels: Any = ("bug",), **more: Any) -> Any:
        [tool] = self.tools.values()
        args = {"comment": comment, "labels": list(labels), **more}
        return json.loads(tool["handler"](args, session_id="s"))

    def draft(self, **given: Any) -> str:
        assert "result" in self.hand_in(**given)
        draft: str = re.findall(r"/triage approve (\w+)", self.text())[-1]
        return draft

    def end(self, **outcome: bool) -> None:
        self.hooks["on_session_end"](session_id="s", platform="webhook", **outcome)

    def say(
        self, text: str, user: Any = OPERATOR, chat: Any = OPERATOR, on: str = "telegram"
    ) -> str:
        source = types.SimpleNamespace(
            platform=types.SimpleNamespace(value=on), user_id=user, chat_id=chat
        )
        reply: str = self.commands["triage"](text, source=source, session_key="k", platform=on)
        return reply

    def text(self) -> str:
        return "".join(message["text"] for message in self.told)

    def posted(self) -> list[tuple[str, Any]]:
        return [(path, body) for method, path, body in self.github if method != "GET"]


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Lab]:
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status: int, body: Any) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            if status == 301:
                self.send_header("Location", found.address + "/repositories/1/issues/7")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            found.github.append(("GET", self.path, None))
            if "/comments?" in self.path:
                return self.answer(200, [{"body": body} for body in found.comments])
            if "/labels?" not in self.path:
                return self.answer(200, {})
            page = int(re.findall(r"[?&]page=(\d+)", self.path)[0])
            names = found.labels[(page - 1) * 100 : page * 100]
            self.answer(200, [{"name": name} for name in names])

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/bot42:made-up/sendMessage":
                if found.telegram_works:
                    found.told.append(body)
                return self.answer(200 if found.telegram_works else 500, {"ok": True})
            assert self.headers["Authorization"] == "Bearer made-up"
            refused = self.path.rsplit("/", 1)[1] in found.refuse
            if not refused or found.takes_before_it_refuses:
                found.github.append(("POST", self.path, body))
                found.comments += [body["body"]] if "body" in body else []
            if refused:
                return self.answer(found.refusal, {})
            self.answer(200, {})

        do_PATCH = do_PUT = do_DELETE = do_POST

        def log_message(self, *_: object) -> None:
            pass

    (tmp_path / "alloc" / "data").mkdir(parents=True)
    (tmp_path / "alloc" / "data" / "github-token").write_text("made-up\n")
    for name, value in {
        "HERMES_HOME": tmp_path,
        "NOMAD_ALLOC_DIR": tmp_path / "alloc",
        "TELEGRAM_BOT_TOKEN": "42:made-up",
        "TELEGRAM_HOME_CHANNEL": OPERATOR,
    }.items():
        monkeypatch.setenv(name, str(value))
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    found = Lab(tmp_path, f"http://127.0.0.1:{server.server_port}")
    context = types.ModuleType("gateway.session_context")
    vars(context)["get_session_env"] = lambda name, default="": getattr(
        found.current, "values", {}
    ).get(name.removeprefix("HERMES_SESSION_"), default)
    constants = types.ModuleType("hermes_constants")
    vars(constants)["get_hermes_home"] = lambda: found.home
    monkeypatch.setitem(sys.modules, "hermes_constants", constants)
    monkeypatch.setitem(sys.modules, "gateway", types.ModuleType("gateway"))
    monkeypatch.setitem(sys.modules, "gateway.session_context", context)
    yield found
    server.shutdown()
    server.server_close()


GET_ISSUE = "mcp__github__get_issue"
GET_FILE = "mcp__github__get_file_contents"
OWN = {"owner": "octo", "repo": "demo"}


def shapes(name: str, args: dict[str, Any]) -> list[dict[str, Any]]:
    """The ways in which Hermes 1.1.2 takes a `tool_call`."""
    call = {"name": name, "arguments": args}
    text = {"name": name, "arguments": json.dumps(args)}
    return [call, text, {"calls": [call]}, {"calls": json.dumps([call])}]


def test_a_triage_run_gets_only_the_named_tools(lab: Lab) -> None:
    lab.run()
    refused = """terminal execute_code write_file cronjob_manage delegate_task send_message
        ask_diagnostician mcp__mac__mail_search mcp__github__add_issue_comment
        mcp__github__update_issue mcp__github__create_issue mcp__github__push_files
        mcp__github__search_code an_invented_tool""".split()
    issue = {**OWN, "issue_number": 7}
    for tool in refused:
        assert lab.blocks(tool, issue), tool
        for shape in shapes(tool, issue):
            assert lab.blocks("tool_call", shape), (tool, shape)
        mixed = [{"name": GET_ISSUE, "arguments": issue}, {"name": tool, "arguments": issue}]
        assert lab.blocks("tool_call", {"calls": mixed}), tool
    shapeless: list[dict[str, Any]] = [{}, *({"calls": calls} for calls in ([], "x", [1], 1))]
    for broken in shapeless:
        assert lab.blocks("tool_call", broken), broken
    nested = {"name": "tool_call", "arguments": {"name": GET_ISSUE, "arguments": issue}}
    assert lab.blocks("tool_call", nested)

    # Hermes shows the tools of plugins and MCP servers only through these.
    [draft_tool] = lab.tools
    for tool, args in ((GET_ISSUE, issue), (draft_tool, {"comment": "x", "labels": []})):
        assert not lab.blocks(tool, args)
        for shape in shapes(tool, args):
            assert not lab.blocks("tool_call", shape), shape
    assert not lab.blocks(GET_ISSUE, {**OWN, "issue_number": "7"})
    raw = '{"comment": "two\nlines", "labels": []}'
    assert not lab.blocks("tool_call", {"calls": [{"name": draft_tool, "arguments": raw}]})
    assert not lab.blocks("tool_search", {"queries": ["issue"]})
    assert not lab.blocks("tool_describe", {"names": [GET_ISSUE]})

    lab.session("webhook", "webhook:another-route", "run-1")
    assert lab.blocks("terminal")
    lab.session("telegram", OPERATOR, OPERATOR)
    assert not lab.blocks("terminal")


def test_only_a_triage_run_gets_a_tool_in_the_triage_profile(lab: Lab) -> None:
    """A cron job can deliver to a profile, and its text starts a turn there."""
    lab.run()
    lab.home = lab.folder / "profiles" / "triage"
    issue = {**OWN, "issue_number": 7}
    assert not lab.blocks(GET_ISSUE, issue)
    for platform in ("", "telegram", "cron", "bot_chat", "a2a"):
        lab.session(platform, OPERATOR, OPERATOR)
        for tool in ("terminal", "read_file", "tool_search", GET_ISSUE, *lab.tools):
            assert lab.blocks(tool, issue), (platform, tool)
            assert lab.blocks("tool_call", {"name": tool, "arguments": issue}), (platform, tool)
    lab.home = lab.folder
    assert not lab.blocks("terminal")


def test_a_triage_run_reads_only_its_own_repository(lab: Lab) -> None:
    lab.run()
    assert not lab.blocks(GET_FILE, {**OWN, "path": "src/a b/[id].py", "branch": "main"})
    assert not lab.blocks("mcp__github__list_issues", {"owner": "Octo", "repo": "Demo"})
    others: list[dict[str, Any]] = [
        {"owner": "other", "repo": "demo"},
        {"owner": "octo", "repo": "private"},
        {"owner": "octo"},
        {"repo": "demo"},
        {"owner": "octo/demo/contents/../../..", "repo": "private"},
    ]
    for tool in (GET_ISSUE, "mcp__github__list_issues", GET_FILE):
        for args in others:
            assert lab.blocks(tool, {"path": "a", "issue_number": 7, **args}), (tool, args)
    # The server pastes these into the URL, where `..` leads to another repository.
    away = "private/contents/key"
    for path in (
        *(f"../../{away}", f"a/../../../{away}", f"%2e%2e/%2e%2e/{away}", f"..\\..\\{away}"),
        *(f".\t./.\n./{away}", "./a", "a?ref=x", "a#b", 7),
    ):
        assert lab.blocks(GET_FILE, {**OWN, "path": path}), path
        assert lab.blocks(GET_FILE, {**OWN, "path": "a", "branch": path}), path
    assert lab.blocks(GET_ISSUE, {**OWN, "issue_number": f"../../{away}"})
    for query in ("repo:octo/private key", "key"):
        assert lab.blocks("mcp__github__search_code", {"q": query})
        assert lab.blocks("mcp__github__search_issues", {"q": query})

    lab.session("webhook", f"webhook:{triage()[0]}", "a-run-without-an-event")
    assert lab.blocks(GET_ISSUE, {**OWN, "issue_number": 7})


def test_the_event_decides_where_a_draft_goes(lab: Lab) -> None:
    lab.run("run-1", "octo/demo", 7)
    lab.run("run-2", "octo/second", 9)
    user = f"webhook:{triage()[0]}"
    lab.session("webhook", user, "run-1")
    first = lab.draft(comment="One.", repo="octo/evil", issue=1, issue_number=1, owner="evil")
    lab.session("webhook", user, "run-2")
    second = lab.draft(comment="Two.")
    lab.say(f"approve {second}")
    lab.say(f"approve {first}")
    comments = [(path, body["body"]) for path, body in lab.posted() if "body" in body]
    assert comments == [
        ("/repos/octo/second/issues/9/comments", "Two."),
        ("/repos/octo/demo/issues/7/comments", "One."),
    ]
    lab.session("telegram", OPERATOR, OPERATOR)
    assert "error" in lab.hand_in()


def test_the_operator_gets_the_whole_draft_as_plain_text(lab: Lab) -> None:
    start = "**Bold** [safe](https://example.invalid/hidden) 🙂 é\n\n- `code`\n"
    comment = start + "🙂" * (lab.plugin.MAX_COMMENT - len(start))
    lab.run()
    draft = lab.draft(comment=comment, labels=["bug", "docs"])
    text = lab.text()
    assert text.endswith(comment)
    for part in ("octo/demo#7", "bug, docs", f"/triage approve {draft}", f"/triage drop {draft}"):
        assert part in text.removesuffix(comment)
    assert len(lab.told) > 1
    for message in lab.told:
        assert message["chat_id"] == OPERATOR
        assert "parse_mode" not in message
        assert len(message["text"].encode("utf-16-le")) // 2 <= 4096
    source = PLUGIN.read_text()
    assert "send_message_tool" not in source and "post_message" not in source


@pytest.mark.parametrize("case", ["long", "empty", "blank", "hidden", "blanks", "label"])
def test_a_draft_the_operator_cannot_read_is_refused(lab: Lab, case: str) -> None:
    given: dict[str, Any]
    given, said = {
        "long": ({"comment": "x" * (lab.plugin.MAX_COMMENT + 1)}, "maximum"),
        "empty": ({"comment": ""}, "empty"),
        "blank": ({"comment": " \n"}, "empty"),
        "hidden": ({"comment": "a\u202eb"}, "U+202E"),
        "blanks": ({"comment": "a\U000e0141\u3164\u2800\ufe01b"}, "U+E0141"),
        "label": ({"labels": ["bug", "invented"]}, "invented"),
    }[case]
    lab.run()
    assert said in lab.hand_in(**given)["error"]
    assert lab.told == []
    assert lab.plugin.execute("SELECT * FROM drafts")[1] == []
    # The model may correct it.
    lab.draft()


def test_a_draft_that_telegram_refused_is_not_kept(lab: Lab) -> None:
    lab.run()
    lab.telegram_works = False
    answer = lab.hand_in()
    assert "error" in answer and "made-up" not in answer["error"]
    assert lab.plugin.execute("SELECT * FROM drafts")[1] == []
    lab.telegram_works = True
    lab.draft()


def test_nothing_is_posted_before_approval(lab: Lab) -> None:
    lab.run()
    draft = lab.draft(comment="A draft.")
    assert "error" in lab.hand_in(comment="A second one.")
    lab.end(completed=True, failed=False)
    lab.load()
    lab.run()
    assert "A draft." in lab.text() and draft in lab.text()
    assert lab.posted() == []


def test_an_approval_posts_the_kept_draft_once(lab: Lab) -> None:
    comment = "Line one.\n\n  **Two** 🙂"
    lab.run()
    draft = lab.draft(comment=comment, labels=["bug", "docs"])
    lab.load()
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lab.say, [f"approve {draft}"] * 8))
    lab.say(f"approve {draft}")
    # GitHub's POST on `labels` adds to the ones that the issue has.
    assert lab.posted() == [
        ("/repos/octo/demo/issues/7/comments", {"body": comment}),
        ("/repos/octo/demo/issues/7/labels", {"labels": ["bug", "docs"]}),
    ]
    assert sum(reply.startswith("Posted") for reply in replies) == 1


def test_a_draft_without_labels_posts_only_the_comment(lab: Lab) -> None:
    lab.run()
    assert lab.say(f"approve {lab.draft(labels=[])}").startswith("Posted")
    assert [path for path, _ in lab.posted()] == ["/repos/octo/demo/issues/7/comments"]


def test_what_does_not_show_is_taken_out_before_the_operator_reads_it(lab: Lab) -> None:
    lab.run()
    draft = lab.draft(comment="Done \u2714\ufe0f \t \nNext.  \n")
    assert lab.text().endswith("Done \u2714\nNext.")
    lab.say(f"approve {draft}")
    assert lab.comments == ["Done \u2714\nNext."]


@pytest.mark.parametrize("part", ["comments", "labels"])
def test_a_half_posted_draft_is_told_and_not_doubled(lab: Lab, part: str) -> None:
    lab.run()
    draft = lab.draft()
    lab.refuse = {part}
    reply = lab.say(f"approve {draft}")
    names = {"comments": "for the comment", "labels": "for the labels"}
    assert names.pop(part) in reply
    assert names.popitem()[1] not in reply
    lab.refuse = set()
    assert lab.say(f"approve {draft}").startswith("Posted")
    lab.say(f"approve {draft}")
    assert lab.comments == ["Fine."]
    assert any(path.endswith("/labels") for path, _ in lab.posted())


def test_a_comment_that_github_took_before_its_error_is_not_doubled(lab: Lab) -> None:
    lab.run()
    draft = lab.draft()
    lab.refuse, lab.refusal, lab.takes_before_it_refuses = {"comments"}, 502, True
    assert "No confirmation for the comment" in lab.say(f"approve {draft}")
    lab.load()
    assert lab.say(f"approve {draft}").startswith("Posted")
    assert lab.comments == ["Fine."]


def test_a_draft_that_was_not_sent_can_be_approved_again(lab: Lab) -> None:
    lab.run()
    draft = lab.draft()
    token = lab.folder / "alloc" / "data" / "github-token"
    token.rename(token.with_suffix(".away"))
    assert "not fully posted" in lab.say(f"approve {draft}")
    token.with_suffix(".away").rename(token)
    assert lab.say(f"approve {draft}").startswith("Posted")
    assert lab.comments == ["Fine."]


def test_a_redirect_is_not_taken_for_a_post(lab: Lab) -> None:
    """GitHub answers so for an issue that moved to another repository."""
    lab.run()
    draft = lab.draft()
    lab.refuse, lab.refusal = {"comments", "labels"}, 301
    assert "not fully posted" in lab.say(f"approve {draft}")
    assert not any("/repositories/" in path for _, path, _ in lab.github)


def test_a_dropped_draft_is_never_posted(lab: Lab) -> None:
    lab.run()
    draft = lab.draft()
    assert lab.say(f"drop {draft}") == f"Dropped draft {draft}."
    assert "no such draft" in lab.say(f"approve {draft}")
    assert "no such draft" in lab.say(f"drop {draft}")
    assert "no such draft" in lab.say("approve another")
    assert lab.posted() == []


def test_only_the_operator_can_decide(lab: Lab) -> None:
    lab.run()
    draft = lab.draft(comment="Not for others.")
    others: list[dict[str, Any]] = [
        {"user": "999", "chat": "999"},
        {"user": "999"},
        {"user": None},
        {"chat": "-100200"},
        *({"on": platform} for platform in ("email", "a2a", "webhook")),
    ]
    for word in ("approve", "drop"):
        for sender in others:
            reply = lab.say(f"{word} {draft}", **sender)
            assert "Only the operator" in reply and "Not for others" not in reply, sender
    assert lab.posted() == []
    assert "/triage approve ID" in lab.say("")
    assert lab.say(f"approve {draft}", user=int(OPERATOR), chat=int(OPERATOR)).startswith("Posted")


@pytest.mark.parametrize("completed", [True, False])
def test_a_run_without_a_draft_is_reported(lab: Lab, completed: bool) -> None:
    outcome = {"completed": completed, "failed": not completed}
    lab.run()
    lab.hand_in(comment="")
    lab.end(**outcome)
    lab.end(**outcome)
    [message] = lab.told
    assert message["chat_id"] == OPERATOR and "octo/demo#7" in message["text"]

    lab.run("run-2")
    lab.draft()
    lab.end(**outcome)
    lab.session("telegram", OPERATOR, OPERATOR)
    lab.end(**outcome)
    assert len(lab.told) == 2


# --- the pages


def test_the_operator_is_told_how_to_decide_and_what_is_public() -> None:
    how_to = " ".join((PAGES / "how-to" / "hand-a-github-issue-to-hermes.md").read_text().split())
    assert "/triage approve" in how_to and "/triage drop" in how_to
    assert "do not reply to the draft" in how_to
    assert "remove the label and add it again" in how_to
    routes = (PAGES / "reference" / "edge-routes.md").read_text()
    assert "8443" in routes and triage_path() in routes
    [record] = (REPO_ROOT / ".okf" / "decisions").glob("*-github-reaches-hermes-*.md")
    text = " ".join(record.read_text().split())
    assert "public certificate logs" in text and "firebat" in text
