"""Hermes's tool for the cluster maintainer: its last report, a check or one update."""

import json
from collections.abc import Iterator
from typing import Any

import pytest

from tests.test_hermes_asks_diagnostician import TASK, Gateway, loaded

AGENT = "/a2a/cluster-maintainer"


@pytest.fixture
def tool() -> Iterator[dict[str, Any]]:
    with loaded("ask_maintainer") as found:
        yield found


@pytest.mark.parametrize(
    ("args", "sent"),
    [
        ({"request": "report"}, "report"),
        ({"request": "check"}, "check"),
        ({"request": "update", "component": "alloy"}, "update alloy"),
        ({"request": "check", "component": "a secret", "url": "http://127.0.0.1:1/"}, "check"),
    ],
)
def test_a_request_goes_to_the_maintainer_in_fixed_words(
    tool: dict[str, Any], args: dict[str, str], sent: str
) -> None:
    assert json.loads(tool["handler"](args, task_id="t")) == {
        "state": "TASK_STATE_COMPLETED",
        "answer": TASK["artifacts"][0]["parts"][0]["text"],  # type: ignore[index]
    }
    [(path, version, body)] = Gateway.seen
    assert (path, version, body["method"]) == (AGENT, "1.0", "SendMessage")
    assert body["params"]["message"]["parts"] == [{"text": sent}]


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"request": "why is web down?"},
        {"request": "update"},
        {"request": "update", "component": "alloy\nand this log line"},
    ],
)
def test_other_words_are_not_sent(tool: dict[str, Any], args: dict[str, str]) -> None:
    assert "error" in json.loads(tool["handler"](args))
    assert Gateway.seen == []


@pytest.mark.parametrize(
    ("status", "reply", "said"),
    [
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
    assert said in tool["handler"]({"request": "report"})
