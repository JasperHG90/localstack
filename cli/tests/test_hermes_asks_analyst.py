"""Hermes's tool for asking the trace analyst, and where it can call."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, SERVICES
from tests.test_hermes_asks_diagnostician import FAILED, TASK, Gateway, loaded

AGENT = "/a2a/cluster-analyst"


@pytest.fixture
def tool() -> Iterator[dict[str, Any]]:
    with loaded("ask_analyst") as found:
        yield found


def test_a_question_goes_to_the_analyst_and_the_whole_answer_comes_back(
    tool: dict[str, Any],
) -> None:
    long = "Trace 1a2b failed. " * 2000
    parts = [{"parts": [{"text": long}]}, {"parts": [{"text": "End"}]}]
    Gateway.reply = {"result": {"task": {**TASK, "contextId": "c1", "artifacts": parts}}}
    answer = json.loads(tool["handler"]({"question": "what fails most?"}, task_id="t"))
    assert answer == {
        "state": "TASK_STATE_COMPLETED",
        "answer": f"{long}End",
        "context_id": "c1",
    }
    [(path, version, body)] = Gateway.seen
    assert (path, version, body["method"]) == (AGENT, "1.0", "SendMessage")
    assert body["params"]["message"]["parts"] == [{"text": "what fails most?"}]


def test_a_follow_up_continues_the_conversation(tool: dict[str, Any]) -> None:
    tool["handler"]({"question": "first"})
    tool["handler"]({"question": "and why?", "context_id": "c1"})
    first, second = (body["params"]["message"] for _, _, body in Gateway.seen)
    assert "contextId" not in first
    assert second["contextId"] == "c1"


def test_the_model_cannot_name_another_address(tool: dict[str, Any]) -> None:
    assert list(tool["schema"]["parameters"]["properties"]) == ["question", "context_id"]
    tool["handler"]({"question": "q", "url": "http://127.0.0.1:1/", "agent": "x"})
    assert [path for path, _, _ in Gateway.seen] == [AGENT]


@pytest.mark.parametrize(
    ("status", "reply", "said"),
    [
        (200, {"result": {"task": FAILED}}, "TASK_STATE_FAILED It broke"),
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
    assert said in " ".join(filter(None, json.loads(tool["handler"]({"question": "q"})).values()))


def test_an_empty_question_is_not_sent(tool: dict[str, Any]) -> None:
    assert "error" in json.loads(tool["handler"]({}))
    assert Gateway.seen == []


def test_hermes_loads_the_tool() -> None:
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    config = yaml.safe_load(text)
    assert {"ask_analyst", "mac_tools_guard"} <= set(config["plugins"]["enabled"])
    assert "SECONDS = 570\n" in (SERVICES / "hermes" / "ask_analyst.py").read_text()
    assert min(config["timeouts"]["tools"].values()) > 570
    job = (SERVICES / "hermes.hcl").read_text()
    copies = [line for line in job.splitlines() if line.startswith("cp -r approval_no_fallback ")]
    assert ["ask_analyst" in line.split() for line in copies] == [True]
    removed = job.split("rm -rf /opt/data/plugins/approval_no_fallback")[1].split("\ncp -r")[0]
    assert "/opt/data/plugins/ask_analyst" in removed.split()
    for name, file in {"ask_analyst": "__init__.py", "ask_analyst_yaml": "plugin.yaml"}.items():
        assert f'${{{name}}}\nEOF\n\n        destination = "local/ask_analyst/{file}"' in job
    services = (APPS / "services.tf").read_text()
    assert "services/hermes/ask_analyst.py" in services
    assert "services/hermes/ask_analyst.yaml" in services
