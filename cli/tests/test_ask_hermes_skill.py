"""The ask-hermes skill: what its script sends, prints and refuses to hide."""

import json
import os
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
SKILL = REPO_ROOT / ".claude" / "skills" / "ask-hermes"
SCRIPT = (SKILL / "ask_hermes.py").read_text()
ADDRESS = "https://agentgateway.lab.orangecluster.nl/a2a/hermes"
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
    calls: list[tuple[str | None, dict[str, Any]]]


class Handler(BaseHTTPRequestHandler):
    server: FakeGateway

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.headers["Authorization"], body))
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
    tmp_path: Path, gateway: FakeGateway, text: str, *arguments: str, login: str = LOGIN
) -> subprocess.CompletedProcess[str]:
    assert SCRIPT.count(ADDRESS) == 1
    script = tmp_path / "ask_hermes.py"
    script.write_text(SCRIPT.replace(ADDRESS, f"http://127.0.0.1:{gateway.server_port}/"))
    commands = {
        "localstack": login,
        "vault": VAULT,
    }
    for name, line in commands.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{line}\n")
        (tmp_path / name).chmod(0o755)
    return subprocess.run(
        [sys.executable, str(script), *arguments],
        input=text,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_a_message_arrives_word_for_word_and_the_reply_comes_back(
    tmp_path: Path, gateway: FakeGateway
) -> None:
    text = 'What\'s `2 + 2`?\nSay "$HOME" too.'
    done = ask(tmp_path, gateway, text)

    assert json.loads(done.stdout) == {
        "contextId": "ctx-1",
        "state": "TASK_STATE_COMPLETED",
        "reply": "four",
    }
    [(authorization, call)] = gateway.calls
    assert authorization == "Bearer gateway-token"
    assert call["method"] == "SendMessage"
    assert call["params"]["message"]["parts"] == [{"text": text}]
    assert call["params"]["message"]["contextId"]
    assert "gateway-token" not in done.stdout + done.stderr


def test_a_conversation_continues_under_a_new_message_id(
    tmp_path: Path, gateway: FakeGateway
) -> None:
    for _ in range(2):
        ask(tmp_path, gateway, "go on", "--context", "ctx-1")

    first, second = (call["params"]["message"] for _, call in gateway.calls)
    assert first["contextId"] == second["contextId"] == "ctx-1"
    assert first["messageId"] != second["messageId"]


def test_a_dropped_message_is_an_error(tmp_path: Path, gateway: FakeGateway) -> None:
    """Hermes answers completed and empty while it starts."""
    gateway.task = {"contextId": "ctx-1", "status": {"state": "TASK_STATE_COMPLETED"}}
    done = ask(tmp_path, gateway, "hello")

    assert done.returncode != 0
    assert "Hermes returned no reply" in done.stderr


def test_a_task_hermes_gave_up_on_is_an_error(tmp_path: Path, gateway: FakeGateway) -> None:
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

    [(_, call)] = gateway.calls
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
