"""The label `Hermes` on a GitHub issue: the workflow that sends the event, the run that may
only read, the draft on Telegram and the operator's decision (ADR 0085 and 0087).

GitHub, Telegram and Hermes are made up here. The real Hermes was
tried in spikes hermes-triages-github-issues/1 and 3, and the real workflow in
triage-label-through-lab-auth/1.
"""

import hashlib
import hmac
import http.client
import importlib.util
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
import types
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, REPO_ROOT, SERVICES, _block, _gateway
from tests.test_hermes_on_macbook import run_config_step
from tests.test_maintainer_report import DIAGNOSIS, PATH, TRACES, _start_script, _webhook

PLUGIN = SERVICES / "hermes" / "github_triage.py"
SHIP = SERVICES / "hermes" / "github_ship.py"
SECRET = "GITHUB_TRIAGE_WEBHOOK_SECRET"
BUILD = "github-ship"
REPORTS = {path.rsplit("/", 1)[1] for path in (PATH, DIAGNOSIS, TRACES)}
OPERATOR = "4242"
PAGES = REPO_ROOT / "docs"


# --- the route and its secret


def triage() -> tuple[str, dict[str, Any]]:
    others = REPORTS | {BUILD}
    [(name, route)] = [r for r in _webhook()["extra"]["routes"].items() if r[0] not in others]
    return name, route


def triage_path() -> str:
    return f"/webhooks/{triage()[0]}"


def test_the_route_takes_only_the_operators_label() -> None:
    extra = _webhook()["extra"]
    assert set(extra["routes"]) == REPORTS | {triage()[0], BUILD}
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

    kept = (APPS / "secrets.tf").read_text()
    assert "byte_length = 32" in _block(kept, 'resource "random_id" "github_triage" {')
    source = "random_id.github_triage.b64_url"
    stored = _block(kept, 'resource "vault_kv_secret_v2" "hermes_github_triage" {')
    assert source in stored
    assert kept.count(source) == 1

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
                "GITHUB_SHIP_WEBHOOK_SECRET": "a-Real",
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


# --- the path through the gateway


def test_the_gateway_passes_on_one_exact_path_for_post(tmp_path: Path) -> None:
    backend = {"host": f"127.0.0.1:{_webhook()['extra']['port']}"}
    routes = [r for r in _gateway(tmp_path)["routes"] if backend in r["backends"]]
    assert [m for r in routes for m in r["matches"]] == [
        {"path": {"exact": path}} for path in (PATH, DIAGNOSIS, TRACES, triage_path())
    ]
    assert routes[-1]["policies"] == {
        "authorization": {"rules": [{"require": 'request.method == "POST"'}]}
    }


# --- the workflow that brings the event into the lab


WORKFLOWS = REPO_ROOT / ".github" / "workflows"
SHARED = WORKFLOWS / "hermes-event.yaml"
GATEWAY = "https://agentgateway.lab.orangecluster.nl"
KEY = "made-up/secret+value=="


def workflow(path: Path) -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load(path.read_text())
    # PyYAML reads the bare key `on` as the boolean True.
    loaded["on"] = loaded.pop(True)
    return loaded


def shared_job() -> dict[str, Any]:
    [job] = workflow(SHARED)["jobs"].values()
    return dict(job)


def test_the_shared_workflow_starts_only_for_the_owners_label() -> None:
    assert workflow(SHARED)["on"] == "workflow_call"
    condition = shared_job()["if"]

    def starts(label: str, actor: str) -> bool:
        text = condition.replace("github.event.label.name", repr(label))
        text = text.replace("github.actor_id", repr(actor))
        text = text.replace("github.repository_owner_id", repr("1")).replace("&&", "and")
        assert "github." not in text and "||" not in text
        return bool(eval(text, {"__builtins__": {}}))  # noqa: S307

    assert starts("Hermes", "1")
    for label, actor in (("Hermes", "2"), ("bug", "1"), ("bug", "2")):
        assert not starts(label, actor), (label, actor)


class Sent:
    """One run of the workflow's script, with Vault and the gateway made up."""

    def __init__(self, folder: Path, status: int, reply: dict[str, str] | None) -> None:
        self.event = ('{"action":  "labeled", "issue": {"title": "Caf\u00e9 \u2713"}}\n\n').encode()
        self.requests: list[tuple[str, str, dict[str, str], bytes]] = []
        sent = self

        class Lab(BaseHTTPRequestHandler):
            def answer(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                headers = {name.lower(): value for name, value in self.headers.items()}
                sent.requests.append((self.command, self.path, headers, body))
                vault = self.path.startswith("/v1/")
                answer = {"data": {"data": {"secret": KEY}}} if vault else reply
                self.send_response(200 if vault else status)
                self.end_headers()
                self.wfile.write(json.dumps(answer).encode())

            do_GET = do_POST = answer  # noqa: N815

            def log_message(self, *_: object) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Lab)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        lab = f"http://127.0.0.1:{server.server_port}"
        [step] = [s for s in shared_job()["steps"] if "run" in s]
        assert step["shell"] == "python"
        assert step["env"]["HERMES"] == f"{GATEWAY}{triage_path()}"
        assert step["env"]["EVENT"] == "${{ github.event_name }}"
        (folder / "event.json").write_bytes(self.event)
        # The audit hook sees every program that Python starts.
        (folder / "script.py").write_text(
            "import sys\n"
            "sys.addaudithook(lambda name, args: name in ('subprocess.Popen', 'os.system',"
            " 'os.exec', 'os.posix_spawn') and print('STARTED', args, file=sys.stderr))\n"
            + step["run"]
        )
        self.files = [folder / n for n in ("GITHUB_OUTPUT", "GITHUB_ENV", "GITHUB_STEP_SUMMARY")]
        self.run = subprocess.run(
            [sys.executable, str(folder / "script.py")],
            capture_output=True,
            text=True,
            env={
                "PATH": "/usr/bin:/bin",
                "VAULT_ADDR": lab,
                "VAULT_TOKEN": "made-up-vault-token",
                "EVENT": "issues",
                "HERMES": f"{lab if status else 'http://127.0.0.1:1'}{triage_path()}",
                "GITHUB_EVENT_PATH": str(folder / "event.json"),
                **{file.name: str(file) for file in self.files},
            },
        )
        server.shutdown()
        self.lines = (self.run.stdout + self.run.stderr).splitlines()


ACCEPTED = {"status": "accepted"}


def test_the_shared_workflow_posts_the_signed_event_unchanged(tmp_path: Path) -> None:
    sent = Sent(tmp_path, 202, ACCEPTED)
    assert sent.run.returncode == 0, sent.run.stderr
    [(_, path, asked, _), (method, posted_to, headers, body)] = sent.requests
    assert path == "/v1/secret/data/default/hermes/github-triage"
    assert asked["x-vault-token"] == "made-up-vault-token"
    assert (method, posted_to, body) == ("POST", triage_path(), sent.event)
    wanted = hmac.new(KEY.encode(), sent.event, hashlib.sha256).hexdigest()
    assert headers["x-hub-signature-256"] == f"sha256={wanted}"
    assert headers["x-github-event"] == "issues"


def test_a_repeated_job_succeeds_when_hermes_has_the_event(tmp_path: Path) -> None:
    assert Sent(tmp_path, 200, {"status": "duplicate"}).run.returncode == 0


@pytest.mark.parametrize(
    ("status", "reply"),
    [
        (404, {"error": "Unknown route: github-triage"}),
        (503, {"error": "busy"}),
        (200, {"status": "ignored", "reason": "filter"}),
        (0, None),
    ],
)
def test_the_shared_workflow_fails_when_hermes_does_not_accept_the_event(
    tmp_path: Path, status: int, reply: dict[str, str] | None
) -> None:
    sent = Sent(tmp_path, status, reply)
    assert sent.run.returncode != 0
    assert any(line.startswith("::error::") for line in sent.lines), sent.lines
    assert "continue-on-error" not in SHARED.read_text()


def test_the_shared_workflow_does_not_show_the_secret(tmp_path: Path) -> None:
    for status in (202, 404):
        sent = Sent(tmp_path, status, ACCEPTED)
        assert f"::add-mask::{KEY}" in sent.lines
        assert not [n for n in sent.lines if KEY in n and n != f"::add-mask::{KEY}"]
        assert not [n for n in sent.lines if n.startswith("STARTED")]
        assert not [file for file in sent.files if file.exists() and KEY in file.read_text()]


def test_a_repository_needs_only_the_short_workflow_that_the_how_to_shows() -> None:
    short = workflow(WORKFLOWS / "hermes.yaml")
    assert short["on"] == {"issues": {"types": ["labeled"]}}
    [job] = short["jobs"].values()
    assert job["uses"] == "JasperHG90/localstack/.github/workflows/hermes-event.yaml@main"
    assert job.get("permissions", short.get("permissions"))["id-token"] == "write"
    page = (PAGES / "how-to" / "hand-a-github-issue-to-hermes.md").read_text()
    [block] = re.findall(r"```yaml\n(.*?)```", page, re.S)
    shown = yaml.safe_load(block)
    shown["on"] = shown.pop(True)
    assert shown == short
    for needed in (".github/workflows/hermes.yaml", "`lab`", "`Hermes`", "GitHub App"):
        assert needed in page, needed


def test_nothing_opens_a_public_path() -> None:
    about_search = {
        "docs/reference/retrieval-quality.md",
        "deployments/applications/openobserve/dashboards/openviking.json",
    }
    listed = subprocess.run(
        ["git", "ls-files", "bootstrap", "deployments", "docs"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\n")
    texts = {
        name: (REPO_ROOT / name).read_bytes().lower()
        for name in listed
        if name and (REPO_ROOT / name).is_file()
    }
    assert len(texts) > 100
    assert not [n for n, t in texts.items() if b"funnel" in t and n not in about_search]
    assert not [n for n, t in texts.items() if b"turn-on-github-triage" in t]
    assert "docs/how-to/turn-on-github-triage.md" not in texts
    routes = texts["docs/reference/edge-routes.md"]
    assert b"8443" not in routes and b"open to the internet" not in routes


# --- the plugin


def test_the_plugin_is_installed_and_enabled(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    installed = data / "plugins" / "github_triage"
    assert (installed / "__init__.py").read_text().strip() == PLUGIN.read_text().strip()
    assert (installed / "ship.py").read_text().strip() == SHIP.read_text().strip()
    assert yaml.safe_load((installed / "plugin.yaml").read_text())["name"] == "github_triage"
    plugins = yaml.safe_load((data / "config.yaml").read_text())["plugins"]
    assert "github_triage" in plugins["enabled"]
    assert "github_triage" not in plugins["disabled"]


def test_the_triage_runs_in_a_profile_that_knows_nothing_of_the_operator(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    main = yaml.safe_load((data / "config.yaml").read_text())
    [route] = [r for r in main["gateway"]["profile_routes"] if r["profile"] == "triage"]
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
        self.telegram_ok = True
        self.edits: list[dict[str, Any]] = []
        self.eyes: list[str] = []
        self.reactions_work = True
        self.labels = [f"label-{n}" for n in range(100)] + ["bug", "docs"]
        self.load()

    def load(self) -> None:
        """What a restart of Hermes does."""
        name = f"github_triage_{secrets.token_hex(4)}"
        folder = self.folder / name
        folder.mkdir()
        shutil.copy(PLUGIN, folder / "__init__.py")
        shutil.copy(SHIP, folder / "ship.py")
        spec = importlib.util.spec_from_file_location(
            name, folder / "__init__.py", submodule_search_locations=[str(folder)]
        )
        assert spec and spec.loader
        self.plugin = importlib.util.module_from_spec(spec)
        sys.modules[name] = self.plugin
        spec.loader.exec_module(self.plugin)
        vars(self.plugin).update(GITHUB=self.address, TELEGRAM=self.address)
        self.hooks: dict[str, list[Any]] = {}
        self.buttons: dict[str, Any] = {}
        self.tools: dict[str, Any] = {}
        self.commands: dict[str, Any] = {}
        self.plugin.register(
            types.SimpleNamespace(
                register_hook=lambda hook, call: self.hooks.setdefault(hook, []).append(call),
                register_tool=lambda **tool: self.tools.__setitem__(tool["name"], tool),
                register_sdk_button=self.buttons.__setitem__,
                register_command=lambda name, handler, **_: self.commands.__setitem__(
                    name, handler
                ),
            )
        )

    def hook(self, name: str, **given: Any) -> list[Any]:
        return [answer for call in self.hooks[name] if (answer := call(**given)) is not None]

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
        self.hook("pre_gateway_dispatch", event=event, gateway=None, session_store=None)
        self.session("webhook", user, chat)

    def blocks(self, tool: str, args: Any = None) -> bool:
        answers = self.hook("pre_tool_call", tool_name=tool, args=args or {}, session_id="s")
        assert all(answer["action"] == "block" for answer in answers)
        return bool(answers)

    def hand_in(self, comment: str = "Fine.", labels: Any = ("bug",), **more: Any) -> Any:
        tool = self.tools["github_triage_draft"]
        args = {"comment": comment, "labels": list(labels), **more}
        return json.loads(tool["handler"](args, session_id="s"))

    def draft(self, **given: Any) -> str:
        assert "result" in self.hand_in(**given)
        draft: str = re.findall(r"/triage approve (\w+)", self.text())[-1]
        return draft

    def end(self, **outcome: bool) -> None:
        self.hook("on_session_end", session_id="s", platform="webhook", **outcome)

    def say(
        self, text: str, user: Any = OPERATOR, chat: Any = OPERATOR, on: str = "telegram"
    ) -> str:
        source = types.SimpleNamespace(
            platform=types.SimpleNamespace(value=on), user_id=user, chat_id=chat
        )
        reply: str = self.commands["triage"](text, source=source, session_key="k", platform=on)
        return reply

    def keys(self) -> dict[str, str]:
        """The buttons under the last message that has some: text to data."""
        shown = [m["reply_markup"]["inline_keyboard"] for m in self.told if "reply_markup" in m]
        return {key["text"]: key["callback_data"] for row in shown[-1] for key in row}

    def tap(
        self, data: str, user: Any = OPERATOR, chat: Any = OPERATOR, on: str = "telegram"
    ) -> str:
        prefix, _, payload = data.partition(":")
        tap = types.SimpleNamespace(
            platform=on, chat_id=chat, user_id=user, payload=payload, message_id="9", thread_id=None
        )
        reply: str = self.buttons[prefix](tap)
        return reply

    def get(self, path: str) -> tuple[int, Any]:
        """What GitHub answers."""
        if "/comments?" in path:
            return 200, [{"body": body} for body in self.comments]
        if "/labels?" not in path:
            return 200, {}
        page = int(re.findall(r"[?&]page=(\d+)", path)[0])
        return 200, [{"name": name} for name in self.labels[(page - 1) * 100 : page * 100]]

    def post(self, path: str, body: Any) -> tuple[int, Any]:
        refused = path.rsplit("/", 1)[1] in self.refuse
        if not refused or self.takes_before_it_refuses:
            self.github.append(("POST", path, body))
            self.comments += [body["body"]] if "body" in body else []
        return (self.refusal if refused else 200), {}

    def text(self) -> str:
        return "".join(message["text"] for message in self.told)

    def posted(self) -> list[tuple[str, Any]]:
        return [(path, body) for method, path, body in self.github if method != "GET"]


def open_lab[Kind: Lab](
    kind: type[Kind], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Kind]:
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status: int, body: Any) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            if status in (301, 302):
                away = {301: "/repositories/1/issues/7", 302: "/away"}[status]
                self.send_header("Location", found.address + away)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            found.github.append(("GET", self.path, self.headers["Authorization"]))
            self.answer(*found.get(self.path))

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/bot42:made-up/sendMessage":
                if not found.telegram_works:
                    return self.answer(500, {"ok": True})
                found.told.append(body)
                if found.telegram_ok:
                    return self.answer(200, {"ok": True})
                answer = {"ok": False, "description": "Bad Request: message is too long"}
                return self.answer(200, answer)
            if self.path == "/bot42:made-up/editMessageReplyMarkup":
                found.edits.append(body)
                return self.answer(200, {"ok": True})
            assert self.headers["Authorization"] == "Bearer made-up"
            if self.path == "/graphql":
                assert "addReaction" in body["query"] and "EYES" in body["query"]
                if not found.reactions_work:
                    return self.answer(200, {"data": None, "errors": [{"type": "FORBIDDEN"}]})
                found.eyes.append(body["variables"]["id"])
                return self.answer(200, {"data": {}})
            self.answer(*found.post(self.path, body))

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
    found = kind(tmp_path, f"http://127.0.0.1:{server.server_port}")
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


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Lab]:
    yield from open_lab(Lab, tmp_path, monkeypatch)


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
    draft_tool = "github_triage_draft"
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


def test_a_message_that_telegram_does_not_confirm_is_a_failure(lab: Lab) -> None:
    lab.run()
    lab.telegram_ok = False
    answer = lab.hand_in()
    assert "error" in answer and "message is too long" in answer["error"]
    assert lab.plugin.execute("SELECT * FROM drafts")[1] == []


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


def test_the_operator_is_told_how_to_decide() -> None:
    how_to = " ".join((PAGES / "how-to" / "hand-a-github-issue-to-hermes.md").read_text().split())
    assert "/triage approve" in how_to and "/triage drop" in how_to
    assert "do not reply to the draft" in how_to
    assert "remove the label and add it again" in how_to


# --- /triage build (ADR 0088). test_hermes_github_ship.py has what follows it

KEY = "made-up-ship-key"
OWNER = {"id": 8079803, "login": "JasperHG90", "type": "User"}
HERMES = {"id": 7, "login": "hermes[bot]", "type": "Bot"}
TOOL = "github_ship_done"


class Ship(Lab):
    """The lab with a GitHub that has pull requests, and with Hermes's webhook."""

    def __init__(self, folder: Path, address: str) -> None:
        self.private: set[str] = set()
        self.said: dict[str, list[dict[str, Any]]] = {}
        self.pulls: dict[str, dict[str, Any]] = {}
        self.runs: list[dict[str, Any]] = []
        self.number = 100
        self.starts: list[dict[str, Any]] = []
        self.webhook_status = 202
        self.webhook = ""
        self.seen_bodies: set[bytes] = set()
        super().__init__(folder, address)

    def load(self) -> None:
        super().load()
        self.ship = sys.modules[f"{self.plugin.__name__}.ship"]
        vars(self.ship)["WEBHOOK"] = self.webhook

    def look(self) -> None:
        self.ship.look()

    def new_id(self) -> int:
        self.number += 1
        return self.number

    def get(self, path: str) -> tuple[int, Any]:
        if path == "/away":
            return 200, "\n2026-12-31T00:00:00.1Z ##[error]a test broke\n2026 cleaning up"
        where, _, query = path.removeprefix("/repos/").partition("?")
        repo, rest = "/".join(where.split("/")[:2]), "/".join(where.split("/")[2:])
        page = int((re.findall(r"\bpage=(\d+)", query) or ["1"])[0])
        if rest == "":
            return 200, {"private": repo in self.private, "default_branch": "main"}
        if rest == "labels":
            return super().get(path)
        if rest == "pulls":
            head = re.findall(r"head=[^:]+:([^&]+)", query)[0]
            found = [p for link, p in self.pulls.items() if link.startswith(f"{repo}/")]
            return 200, [p for p in found if p["head"]["ref"] == head and p["state"] == "open"]
        if re.fullmatch(r"pulls/\d+", rest):
            return 200, self.pulls[f"{repo}/{rest.split('/')[1]}"]
        if re.fullmatch(r"(issues|pulls)/\d+/(comments|reviews)", rest):
            found = self.said.get(f"{repo}/{rest}", [])
            return 200, found[(page - 1) * 100 : page * 100]
        if rest == "actions/runs":
            sha = re.findall(r"head_sha=(\w+)", query)[0]
            return 200, {"workflow_runs": [r for r in self.runs if r["head_sha"] == sha]}
        if rest.endswith("/jobs"):
            return 200, {"jobs": [{"id": 1, "name": "tests", "conclusion": "failure"}]}
        assert rest == "actions/jobs/1/logs", path
        return 302, {}

    def post(self, path: str, body: Any) -> tuple[int, Any]:
        repo, rest = "/".join(path.split("/")[2:4]), "/".join(path.split("/")[4:])
        before = len(self.comments)
        status, answer = super().post(path, body)
        if rest.endswith("/comments") and len(self.comments) > before:
            self.said.setdefault(f"{repo}/{rest}", []).append(
                {"id": self.new_id(), "body": body["body"], "user": HERMES}
            )
        if rest == "pulls":
            number = self.new_id()
            answer = {
                "number": number,
                "state": "open",
                "html_url": f"https://github.test/{repo}/pull/{number}",
                "head": {"ref": body["head"], "sha": "c1"},
                "base": {"ref": body["base"]},
                "mergeable": True,
            }
            self.pulls[f"{repo}/{number}"] = answer
        return status, answer

    # --- what happens

    def waiting(self, repo: str = "octo/demo", issue: int = 7, text: str = "The plan.") -> str:
        self.run(f"triage-{repo}-{issue}", repo, issue)
        return self.draft(comment=text)

    def begin(self, start: dict[str, Any] | None = None) -> None:
        """Hermes takes a start from its webhook, and the session is that of its run."""
        payload = start or self.starts[-1]
        chat = f"run-{payload['id']}"
        source = types.SimpleNamespace(
            platform=types.SimpleNamespace(value="webhook"),
            user_id=f"webhook:{BUILD}",
            chat_id=chat,
        )
        event = types.SimpleNamespace(source=source, raw_message=payload)
        self.hook("pre_gateway_dispatch", event=event, gateway=None, session_store=None)
        self.session("webhook", f"webhook:{BUILD}", chat)
        self.home = self.folder / "profiles" / "ship"

    def finish(self, **more: Any) -> Any:
        args = {"title": "Fix the thing", "text": "I fixed it.", **more}
        return json.loads(self.tools[TOOL]["handler"](args, session_id="s"))

    def finished_run(self) -> None:
        self.begin()
        assert "result" in self.finish()
        self.end(completed=True, failed=False)

    def opened(self, repo: str = "octo/demo", issue: int = 7) -> dict[str, Any]:
        """A pull request that Hermes opened and that waits."""
        assert "builds" in self.say(f"build {self.waiting(repo, issue)}")
        self.finished_run()
        self.starts.clear()
        self.told.clear()
        return list(self.pulls.values())[-1]

    def write(self, text: str, user: Any = OWNER, kind: str = "comment") -> None:
        [(link, _)] = self.pulls.items()
        repo, number = link.rsplit("/", 1)
        path = {"comment": "issues/{}/comments", "line": "pulls/{}/comments"}.get(
            kind, "pulls/{}/reviews"
        )
        item = {"id": self.new_id(), "body": text, "user": user, "path": "a.py", "line": 3}
        item["node_id"] = f"node-{item['id']}"
        self.said.setdefault(f"{repo}/{path.format(number)}", []).append(item)

    def check(
        self, conclusion: str | None, sha: str, name: str = "lint", event: str = "pull_request"
    ) -> None:
        [pull] = self.pulls.values()
        run = {"id": self.new_id(), "name": name, "head_sha": sha, "conclusion": conclusion}
        run |= {"status": "completed" if conclusion else "in_progress", "event": event}
        self.runs.append(run | {"html_url": f"https://github.test/run/{run['id']}"})

    def push(self, sha: str) -> None:
        [pull] = self.pulls.values()
        pull["head"]["sha"] = sha

    def conflict(self, mergeable: bool | None = False, base: str = "trunk") -> None:
        [pull] = self.pulls.values()
        pull |= {"mergeable": mergeable, "base": {"ref": base}}


def open_ship(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ship]:
    class Webhook(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            wanted = "sha256=" + hmac.new(KEY.encode(), body, hashlib.sha256).hexdigest()
            status, reply = found.webhook_status, "accepted"
            if self.path != f"/webhooks/{BUILD}" or self.headers["X-Hub-Signature-256"] != wanted:
                status = 404
            elif status == 202 and body in found.seen_bodies:
                status, reply = 200, "duplicate"
            elif status == 202:
                found.seen_bodies.add(body)
                found.starts.append(json.loads(body))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps({"status": reply}).encode())

        def log_message(self, *_: object) -> None:
            pass

    monkeypatch.setenv("GITHUB_SHIP_WEBHOOK_SECRET", KEY)
    monkeypatch.setenv("TERMINAL_ENV", "ssh")
    scope = types.ModuleType("terminal_backends.terminal_scope")
    vars(scope)["terminal_env"] = lambda name, default="": "ssh"
    monkeypatch.setitem(sys.modules, "terminal_backends", types.ModuleType("terminal_backends"))
    monkeypatch.setitem(sys.modules, "terminal_backends.terminal_scope", scope)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Webhook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for found in open_lab(Ship, tmp_path, monkeypatch):
        found.webhook = f"http://127.0.0.1:{server.server_port}/webhooks/{BUILD}"
        vars(found.ship)["WEBHOOK"] = found.webhook
        yield found
    server.shutdown()
    server.server_close()


@pytest.fixture
def ship(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Ship]:
    yield from open_ship(tmp_path, monkeypatch)


@pytest.mark.parametrize("approve_first", [False, True])
def test_build_posts_the_draft_and_starts_one_run(ship: Ship, approve_first: bool) -> None:
    draft = ship.waiting()
    if approve_first:
        assert ship.say(f"approve {draft}").startswith("Posted")
        ship.look()
        assert ship.starts == []
    with ThreadPoolExecutor(6) as pool:
        replies = list(pool.map(ship.say, [f"build {draft}"] * 6))
    assert sum("Hermes builds octo/demo#7" in reply for reply in replies) == 1
    ship.load()
    ship.say(f"build {draft}")
    ship.look()
    assert len(ship.starts) == 1
    assert ship.comments == ["The plan."]
    assert ("/repos/octo/demo/issues/7/labels", {"labels": ["bug"]}) in ship.posted()


def test_a_message_names_the_command(ship: Ship) -> None:
    draft = ship.waiting()
    assert f"/triage build {draft}" in ship.text()
    assert "/triage build ID" in ship.say("")


def test_only_the_operator_can_build(ship: Ship) -> None:
    draft = ship.waiting(text="Not for others.")
    others: list[dict[str, Any]] = [
        {"user": "999", "chat": "999"},
        {"user": "999"},
        {"user": None},
        {"chat": "-100200"},
        *({"on": platform} for platform in ("email", "a2a", "webhook")),
    ]
    for sender in others:
        reply = ship.say(f"build {draft}", **sender)
        assert "Only the operator" in reply and "Not for others" not in reply, sender
    assert ship.starts == [] and ship.posted() == []
    ship.say(f"build {draft}")
    assert len(ship.starts) == 1


# --- the buttons under a plan

CHOICES = ["Build it", "Only post it", "Drop it"]
LONG = "\n".join(f"{number}. A step of the plan." for number in range(230))


@pytest.mark.parametrize("text", ["The plan.", LONG])
def test_the_buttons_are_under_the_last_message_of_a_plan(ship: Ship, text: str) -> None:
    draft = ship.waiting(text=text)
    *earlier, last = ship.told
    assert bool(earlier) == (text == LONG)
    assert not any("reply_markup" in message for message in earlier)
    keys = [key for row in last["reply_markup"]["inline_keyboard"] for key in row]
    assert [key["text"] for key in keys] == CHOICES
    [prefix] = ship.buttons
    for key in keys:
        assert key["callback_data"].startswith(f"{prefix}:") and draft in key["callback_data"]
        assert len(key["callback_data"].encode()) <= 64


@pytest.mark.parametrize("choice", CHOICES)
def test_a_tap_decides_once(ship: Ship, choice: str) -> None:
    draft = ship.waiting()
    data = ship.keys()[choice]
    ship.told.clear()
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(ship.tap, [data] * 8))
    answers.append(ship.tap(data))
    assert all(0 < len(answer) <= 200 for answer in answers)
    result = {
        "Build it": "Hermes builds octo/demo#7",
        "Only post it": f"Posted draft {draft}",
        "Drop it": f"Dropped draft {draft}",
    }[choice]
    [message] = ship.told
    assert result in message["text"] and message["chat_id"] == OPERATOR
    assert len(ship.starts) == (choice == "Build it")
    labels = ("/repos/octo/demo/issues/7/labels", {"labels": ["bug"]})
    if choice == "Drop it":
        assert ship.posted() == []
        assert "no such draft" in ship.say(f"approve {draft}") and ship.posted() == []
    else:
        assert ship.comments == ["The plan."] and ship.posted().count(labels) == 1
    left = [key["text"] for row in ship.edits[-1]["reply_markup"]["inline_keyboard"] for key in row]
    assert left == (["Build it"] if choice == "Only post it" else [])
    assert {(edit["chat_id"], edit["message_id"]) for edit in ship.edits} == {(OPERATOR, 9)}
    if choice == "Only post it":
        assert "https://github.com/octo/demo/issues/7" in message["text"]
        ship.tap(ship.edits[-1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"])
        assert len(ship.starts) == 1 and ship.comments == ["The plan."]


@pytest.mark.parametrize("choice", CHOICES)
def test_only_the_operators_tap_counts(ship: Ship, choice: str) -> None:
    draft = ship.waiting()
    data = ship.keys()[choice]
    ship.told.clear()
    others: list[dict[str, Any]] = [
        {"user": "999", "chat": "999"},
        {"user": "999"},
        {"user": None},
        {"user": ""},
        {"chat": "-100200"},
        {"on": "email"},
    ]
    for person in others:
        answer = ship.tap(data, **person)
        assert not any(part in answer for part in ("The plan", "octo/demo", draft)), person
    assert (ship.posted(), ship.starts, ship.told, ship.edits) == ([], [], [], [])
    assert ship.plugin.draft_state(draft) == "waiting"
    ship.tap(data)
    assert len(ship.told) == 1 and ship.plugin.draft_state(draft) != "waiting"


@pytest.mark.parametrize("choice", CHOICES)
def test_a_tap_works_after_a_restart(ship: Ship, choice: str) -> None:
    draft = ship.waiting()
    data = ship.keys()[choice]
    ship.load()
    ship.tap(data)
    assert len(ship.starts) == (choice == "Build it")
    assert all("The plan." in start["task"] for start in ship.starts)
    assert ship.comments == ([] if choice == "Drop it" else ["The plan."])
    states = {"Build it": "built", "Only post it": "done", "Drop it": "dropped"}
    assert ship.plugin.draft_state(draft) == states[choice]


@pytest.mark.parametrize("choice", CHOICES[:2])
def test_a_tap_that_failed_can_be_repeated(ship: Ship, choice: str) -> None:
    ship.waiting()
    data = ship.keys()[choice]
    ship.told.clear()
    ship.refuse = {"comments"}
    ship.tap(data)
    [message] = ship.told
    assert "not fully posted" in message["text"]
    assert ship.edits == [] and ship.starts == []
    ship.refuse = set()
    ship.tap(data)
    assert ship.comments == ["The plan."] and len(ship.starts) == (choice == "Build it")


@pytest.mark.parametrize("error", [OSError("down"), http.client.IncompleteRead(b"")])
def test_the_result_comes_when_the_buttons_cannot_change(
    ship: Ship, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    draft = ship.waiting()
    data = ship.keys()["Drop it"]
    ship.told.clear()
    call = ship.plugin.call

    def broken(url: str, *rest: Any, **more: Any) -> Any:
        if url.endswith("/editMessageReplyMarkup"):
            raise error
        return call(url, *rest, **more)

    monkeypatch.setattr(ship.plugin, "call", broken)
    assert f"Dropped draft {draft}" in ship.tap(data)
    [message] = ship.told
    assert f"Dropped draft {draft}" in message["text"]


def test_a_private_repository_keeps_the_buttons(ship: Ship) -> None:
    ship.waiting()
    data = ship.keys()
    ship.private = {"octo/demo"}
    ship.tap(data["Build it"])
    assert "private" in ship.told[-1]["text"] and ship.edits == [] and ship.starts == []
    ship.tap(data["Only post it"])
    assert ship.comments == ["The plan."]


def test_a_tap_after_the_command_only_clears_the_buttons(ship: Ship) -> None:
    draft = ship.waiting()
    data = ship.keys()
    ship.say(f"build {draft}")
    ship.told.clear()
    ship.tap(data["Drop it"])
    assert ship.told == [] and len(ship.starts) == 1
    assert ship.edits[-1]["reply_markup"] == {"inline_keyboard": []}


def test_the_how_to_tells_of_the_buttons() -> None:
    page = (PAGES / "how-to" / "hand-a-github-issue-to-hermes.md").read_text()
    step = page.split("### Step 4:")[1].split("### Step 5:")[0]
    buttons = [step.index(f"`{choice}`") for choice in CHOICES]
    commands = [step.index(f"/triage {name}") for name in ("build", "approve", "drop")]
    assert min(buttons) < min(commands)
