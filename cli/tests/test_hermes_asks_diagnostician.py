"""Hermes's one tool for asking the cluster maintainer, and where it can call.

The plugin was loaded in the real Hermes image once (spike:hermes-asks-diagnostician/2).
"""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, SERVICES, _block

AGENT = "/a2a/cluster-diagnostician"
TASK = {"status": {"state": "TASK_STATE_COMPLETED"}, "artifacts": [{"parts": [{"text": "Cause"}]}]}
FAILED = {"status": {"state": "TASK_STATE_FAILED", "message": {"parts": [{"text": "It broke"}]}}}


class Gateway(BaseHTTPRequestHandler):
    status = 200
    reply: Any = {}
    seen: list[tuple[str, str | None, Any]] = []

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.seen.append((self.path, self.headers["a2a-version"], body))
        answer = json.dumps(self.reply).encode()
        self.send_response(self.status)
        self.send_header("content-length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *_: Any) -> None:
        pass


class Hermes:
    """What a plugin gets from Hermes when it registers."""

    def register_tool(self, **tool: Any) -> None:
        self.tool = tool


@pytest.fixture
def tool() -> Iterator[dict[str, Any]]:
    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Gateway.status, Gateway.reply, Gateway.seen = 200, {"result": {"task": TASK}}, []
    source = (SERVICES / "hermes" / "ask_diagnostician.py").read_text()
    plugin: dict[str, Any] = {}
    exec(source.replace("${llm_proxy_port}", str(server.server_port)), plugin)
    hermes = Hermes()
    plugin["register"](hermes)
    yield hermes.tool
    server.shutdown()


def test_a_question_goes_to_the_diagnostician(tool: dict[str, Any]) -> None:
    answer = json.loads(tool["handler"]({"question": "why is web down?"}, task_id="t"))
    assert answer == {"state": "TASK_STATE_COMPLETED", "answer": "Cause"}
    [(path, version, body)] = Gateway.seen
    assert (path, version, body["method"]) == (AGENT, "1.0", "SendMessage")
    assert body["params"]["message"]["parts"] == [{"text": "why is web down?"}]


def test_the_model_cannot_name_another_address(tool: dict[str, Any]) -> None:
    assert list(tool["schema"]["parameters"]["properties"]) == ["question"]
    tool["handler"]({"question": "q", "url": "http://127.0.0.1:1/", "agent": "x"})
    assert [path for path, _, _ in Gateway.seen] == [AGENT]


@pytest.mark.parametrize(
    ("status", "reply", "said"),
    [
        (200, {"result": {"task": FAILED}}, "It broke"),
        (503, {}, "HTTP 503. Its board or program is down."),
        (403, {}, "HTTP 403."),
        (200, {"error": {"code": -32600, "message": "too long"}}, "too long"),
        (200, {"result": None}, "no answer"),
    ],
)
def test_a_failure_is_told_to_the_model(
    tool: dict[str, Any], status: int, reply: Any, said: str
) -> None:
    Gateway.status, Gateway.reply = status, reply
    assert said in tool["handler"]({"question": "q"})


def test_an_empty_question_is_not_sent(tool: dict[str, Any]) -> None:
    assert "error" in json.loads(tool["handler"]({}))
    assert Gateway.seen == []


def test_hermes_loads_the_tool_and_waits_for_a_whole_diagnosis() -> None:
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    config = yaml.safe_load(text)
    job = (SERVICES / "hermes.hcl").read_text()
    assert config["plugins"]["enabled"] == ["ask_diagnostician"]
    assert "cp -r /tmp/hermes/ask_diagnostician /opt/data/plugins/\n" in job
    assert '"local/ask_diagnostician:/tmp/hermes/ask_diagnostician:ro"' in job
    assert 'destination = "local/ask_diagnostician/__init__.py"' in job
    assert 'destination = "local/ask_diagnostician/plugin.yaml"' in job
    waits = (SERVICES / "hermes" / "ask_diagnostician.py").read_text()
    assert "SECONDS = 570" in waits
    assert min(config["timeouts"]["tools"].values()) > 570


def test_upstreams_open_a2a_tools_stay_off() -> None:
    """They call any address beside Hermes's tokens, and a cron job names its own toolsets."""
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    assert "a2a" in yaml.safe_load(text)["agent"]["disabled_toolsets"]


def test_the_gateway_lets_hermes_ask_the_diagnostician_only() -> None:
    assert f'program = "diagnostician", path = "{AGENT}"' in (APPS / "services.tf").read_text()
    callers = _block(
        (APPS / "variables.tf").read_text(), 'variable "cluster_maintainer_a2a_callers" {'
    )
    lists = dict(line.split("=") for line in callers.splitlines() if '["' in line)
    assert [name.strip() for name, who in lists.items() if '"hermes"' in who] == ["diagnostician"]
