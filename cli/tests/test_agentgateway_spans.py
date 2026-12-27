"""The gateway's rule for `gen_ai.input.messages`, run by the real gateway.

A rule that fails leaves the field out without an error, so only a run shows it.
"""

import json
import re
import subprocess
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

APPS = Path(__file__).resolve().parents[2] / "deployments" / "applications"
pytestmark = pytest.mark.docker

MODEL = """
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        body = json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Green"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
ThreadingHTTPServer(("127.0.0.1", 9001), Model).serve_forever()
"""

ASK = """
import sys, urllib.request
headers = {"content-type": "application/json", "x-session-id": sys.argv[1]}
url = "http://127.0.0.1:4000/v1/chat/completions"
request = urllib.request.Request(url, sys.stdin.buffer.read(), headers)
print(urllib.request.urlopen(request, timeout=10).status)
"""


def docker(*args: str, stdin: str | None = None, check: bool = True) -> str:
    done = subprocess.run(
        ["docker", *args], input=stdin, capture_output=True, text=True, check=False
    )
    assert not check or done.returncode == 0, done.stderr
    return done.stdout.strip()


def _attributes() -> dict[str, str]:
    """The span attributes, without the Terraform template lines around them."""
    text = (APPS / "services" / "agentgateway" / "gateway.yaml").read_text()
    block = text[text.index("    attributes:\n") : text.index("\nroutes:")]
    loaded: dict[str, str] = yaml.safe_load(block)["attributes"]
    return loaded


@pytest.fixture
def gateway(tmp_path: Path) -> Iterator[str]:
    """The pinned gateway, which logs the attributes instead of sending spans."""
    version = re.search(r'agentgateway_version = "(.+)"', (APPS / "services.tf").read_text())
    assert version
    rules = _attributes()
    config = {
        "config": {"adminAddr": "off", "logging": {"format": "json"}},
        "gateways": {"default": {"port": 4000}},
        "frontendPolicies": {
            "accessLog": {
                "add": {
                    "session": rules["gen_ai.conversation.id"],
                    "asked": rules["gen_ai.input.messages"],
                }
            }
        },
        "llm": {
            "models": [
                {
                    "name": "m",
                    "provider": {
                        "custom": {
                            "providerOverride": "ollama",
                            "formats": [{"type": "completions"}],
                        }
                    },
                    "params": {"baseUrl": "http://127.0.0.1:9001/v1", "apiKey": "x"},
                }
            ]
        },
    }
    (tmp_path / "gateway.yaml").write_text(yaml.safe_dump(config))
    name = f"gateway-spans-{uuid.uuid4().hex[:8]}"
    try:
        docker("run", "-d", f"--name={name}-model", "python:3.13-alpine", "python", "-c", MODEL)
        image = f"cr.agentgateway.dev/agentgateway:v{version.group(1)}"
        docker("create", f"--name={name}", f"--network=container:{name}-model",
               image, "-f", "/tmp/gateway.yaml")  # fmt: skip
        docker("cp", str(tmp_path / "gateway.yaml"), f"{name}:/tmp/gateway.yaml")
        docker("start", name)
        yield name
    finally:
        docker("rm", "-f", name, f"{name}-model", check=False)


def _recorded(gateway: str, session: str, history: list[dict[str, Any]]) -> Any:
    body = json.dumps({"model": "m", "messages": history})
    deadline = time.monotonic() + 30
    while docker("exec", "-i", f"{gateway}-model", "python", "-c", ASK, session,
                 stdin=body, check=False) != "200":  # fmt: skip
        assert time.monotonic() < deadline, docker("logs", gateway)
        time.sleep(0.2)
    while time.monotonic() < deadline:
        logs = subprocess.run(
            ["docker", "logs", gateway], capture_output=True, text=True, check=True
        )
        for line in (logs.stdout + logs.stderr).splitlines():
            if line.startswith("{") and (row := json.loads(line)).get("session") == session:
                return json.loads(row["asked"]) if "asked" in row else None
        time.sleep(0.2)
    pytest.fail(f"the gateway logged no call of {session}")


def test_a_message_without_content_keeps_the_calls_text(gateway: str) -> None:
    call = {"id": "c1", "type": "function", "function": {"name": "look", "arguments": "{}"}}

    def history(**content: Any) -> list[dict[str, Any]]:
        return [
            {"role": "user", "content": "Which color?"},
            {"role": "assistant", **content, "tool_calls": [call]},
            {"role": "tool", "tool_call_id": "c1", "content": "green"},
        ]

    left_out = _recorded(gateway, "left-out", history())
    assert left_out == [
        {"role": "user", "content": "Which color?"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "c1", "type": "function", "name": "look", "args": "{}"}],
        },
        {"role": "tool", "content": "green", "tool_call_id": "c1"},
    ]
    assert _recorded(gateway, "empty", history(content="")) == left_out
    assert _recorded(gateway, "null", history(content=None)) == left_out
