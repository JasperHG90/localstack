"""The lab-agents package: where it installs, and what its script sends, prints and
refuses to hide."""

import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE = REPO_ROOT / "packages" / "lab-agents"
SKILL = PACKAGE / ".apm" / "skills" / "ask-agent"
HOW_TO = REPO_ROOT / "docs" / "how-to" / "ask-the-lab-agents-from-a-coding-agent.md"
GATEWAY = "https://agentgateway.lab.orangecluster.nl"
AGENTS = ["hermes", "cluster-maintainer", "cluster-diagnostician"]
REPLY = {
    "contextId": "ctx-1",
    "status": {"state": "TASK_STATE_COMPLETED"},
    "artifacts": [{"parts": [{"text": "four"}]}],
}


# Each stands in for a command, and answers only the call the script should make.
LOGIN = '[ "$*" = "token vault" ] && echo login'
VAULT = (
    '[ "$VAULT_TOKEN $*" = "login read -address=https://vault.lab.orangecluster.nl '
    '-field=token identity/oidc/token/agentgateway-operator" ] && echo gateway-token'
)


class FakeGateway(HTTPServer):
    task: dict[str, Any] = REPLY
    status = 200
    drop = False
    calls: list[tuple[str, dict[str, str], dict[str, Any]]]


class Handler(BaseHTTPRequestHandler):
    server: FakeGateway

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, dict(self.headers), body))
        if self.server.drop:
            return
        self.send_response(self.server.status)
        self.end_headers()
        self.wfile.write(json.dumps({"result": {"task": self.server.task}}).encode())


@pytest.fixture
def gateway() -> Iterator[FakeGateway]:
    server = FakeGateway(("127.0.0.1", 0), Handler)
    server.calls = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def ask(
    tmp_path: Path,
    gateway: FakeGateway,
    text: str,
    *arguments: str,
    agent: str = "hermes",
    login: str = LOGIN,
) -> subprocess.CompletedProcess[str]:
    source = (SKILL / "ask_agent.py").read_text()
    assert source.count(GATEWAY) == 1
    script = tmp_path / "ask_agent.py"
    script.write_text(source.replace(GATEWAY, f"http://127.0.0.1:{gateway.server_port}"))
    commands = {
        "localstack": login,
        "vault": VAULT,
    }
    for name, line in commands.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{line}\n")
        (tmp_path / name).chmod(0o755)
    return subprocess.run(
        [sys.executable, str(script), agent, *arguments],
        input=text,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("target, skills", [("claude", ".claude"), ("opencode", ".agents")])
def test_the_package_installs_for_each_harness(tmp_path: Path, target: str, skills: str) -> None:
    """At project scope: a global install writes to the real user's folders."""
    pinned = re.search(r'^apm := "(.+)"$', (REPO_ROOT / "justfile").read_text(), re.MULTILINE)
    assert pinned is not None
    project = tmp_path / "project"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    done = subprocess.run(
        [*pinned.group(1).split(), "install", "--target", target, str(PACKAGE)],
        cwd=project,
        env={
            **os.environ,
            "APM_HOME": str(tmp_path / "apm"),
            "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
        },
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr

    for name in ["SKILL.md", "ask_agent.py"]:
        installed = project / skills / "skills" / "ask-agent" / name
        assert installed.read_bytes() == (SKILL / name).read_bytes()


@pytest.mark.parametrize("agent", AGENTS)
def test_a_message_arrives_word_for_word_and_the_reply_comes_back(
    tmp_path: Path, gateway: FakeGateway, agent: str
) -> None:
    text = 'What\'s `2 + 2`?\nSay "$HOME" too.'
    done = ask(tmp_path, gateway, text, agent=agent)

    assert json.loads(done.stdout) == {
        "contextId": "ctx-1",
        "state": "TASK_STATE_COMPLETED",
        "reply": "four",
    }
    [(path, headers, call)] = gateway.calls
    assert path == f"/a2a/{agent}"
    assert headers["Authorization"] == "Bearer gateway-token"
    assert headers["A2A-Version"] == "1.0"
    assert call["method"] == "SendMessage"
    assert call["params"]["message"]["parts"] == [{"text": text}]
    assert call["params"]["message"]["contextId"]
    assert "gateway-token" not in done.stdout + done.stderr


def test_a_conversation_continues_under_a_new_message_id(
    tmp_path: Path, gateway: FakeGateway
) -> None:
    for _ in range(2):
        ask(tmp_path, gateway, "go on", "--context", "ctx-1")

    first, second = (call["params"]["message"] for _, _, call in gateway.calls)
    assert first["contextId"] == second["contextId"] == "ctx-1"
    assert first["messageId"] != second["messageId"]


def test_an_empty_reply_is_an_error(tmp_path: Path, gateway: FakeGateway) -> None:
    """Hermes answers completed and empty while it starts."""
    gateway.task = {"contextId": "ctx-1", "status": {"state": "TASK_STATE_COMPLETED"}}
    done = ask(tmp_path, gateway, "hello", agent="cluster-maintainer")

    assert done.returncode != 0
    assert "cluster-maintainer returned no reply" in done.stderr
    assert "hermes" not in done.stderr.lower()


def test_a_failed_task_is_an_error(tmp_path: Path, gateway: FakeGateway) -> None:
    """Hermes answers its own timeout with HTTP 200 and this text."""
    message = {"parts": [{"text": "[agent did not reply in time]"}]}
    gateway.task = {
        "contextId": "ctx-1",
        "status": {"state": "TASK_STATE_FAILED", "message": message},
    }
    done = ask(tmp_path, gateway, "hello")

    assert done.returncode != 0
    assert json.loads(done.stdout)["reply"] == "[agent did not reply in time]"


def test_a_lost_reply_names_the_conversation(tmp_path: Path, gateway: FakeGateway) -> None:
    gateway.drop = True
    done = ask(tmp_path, gateway, "hello")

    [(_, _, call)] = gateway.calls
    assert done.returncode != 0
    assert "Traceback" not in done.stderr
    assert call["params"]["message"]["contextId"] in done.stderr


def test_a_refused_call_shows_its_status(tmp_path: Path, gateway: FakeGateway) -> None:
    gateway.status = 403
    done = ask(tmp_path, gateway, "hello")

    assert done.returncode != 0
    assert "HTTP 403" in done.stderr
    assert "gateway-token" not in done.stdout + done.stderr


def test_no_login_sends_nothing(tmp_path: Path, gateway: FakeGateway) -> None:
    done = ask(tmp_path, gateway, "hello", login="echo 'permission denied' >&2; exit 1")

    assert done.returncode != 0
    assert "permission denied" in done.stderr
    assert gateway.calls == []


def test_the_how_to_shows_the_install_for_each_harness() -> None:
    blocks = re.findall(r"^```sh\n(.*?)^```", HOW_TO.read_text(), re.MULTILINE | re.DOTALL)
    commands = "\n".join(blocks).replace("\\\n", " ").splitlines()
    installs = [
        line
        for line in commands
        if "apm install" in line and "JasperHG90/localstack/packages/lab-agents" in line
    ]
    targets = {
        name
        for line in installs
        for names in re.findall(r"--target[ =](\S+)", line)
        for name in names.split(",")
    }
    assert {"claude", "opencode"} <= targets
