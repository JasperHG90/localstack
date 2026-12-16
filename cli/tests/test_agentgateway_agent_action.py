"""The agentgateway-agent action hands a job its Vault token and a per-run session.

Its step runs here under bash against a fake Vault, with the files GitHub
gives a step, so the assertions read what a later step would see.
"""

import json
import os
import shutil
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml

# cli/tests/<this file> -> repo root is two up.
ACTION = (
    Path(__file__).resolve().parents[2]
    / ".github"
    / "actions"
    / "agentgateway-agent"
    / "action.yml"
)
TOKEN = "hvs.test-vault-token"
KEY = "eyJ.invented-identity-token.sig"
PREFIX = "/v1/identity/oidc/token/agentgateway-"
HEADER = "x-session-id"


class _Vault(BaseHTTPRequestHandler):
    keys: dict[str, str] = {}
    role = "my-caller"

    def do_GET(self) -> None:
        if self.headers.get("X-Vault-Token") != TOKEN:
            self._reply(403, {"errors": ["permission denied"]})
        elif self.path == "/v1/auth/token/lookup-self":
            self._reply(200, {"data": {"meta": {"role": self.role}}})
        elif self.path.startswith(PREFIX):
            caller = self.path.removeprefix(PREFIX)
            if caller in self.keys:
                self._reply(200, {"data": {"token": self.keys[caller], "ttl": 3600}})
            else:
                self._reply(403, {"errors": ["permission denied"]})
        else:
            self._reply(404, {"errors": []})

    def _reply(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def vault() -> Iterator[str]:
    _Vault.keys = {"my-caller": KEY}
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Vault)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _step() -> dict[str, Any]:
    steps = yaml.safe_load(ACTION.read_text())["runs"]["steps"]
    assert len(steps) == 1
    step: dict[str, Any] = steps[0]
    return step


def _inputs() -> dict[str, str]:
    inputs = yaml.safe_load(ACTION.read_text())["inputs"]
    return {name: spec.get("default", "") for name, spec in inputs.items()}


def _parse_env_file(text: str) -> dict[str, str]:
    """Read a $GITHUB_ENV file the way the runner does, heredoc values included."""
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if "<<" in line and "=" not in line.split("<<", 1)[0]:
            name, delimiter = line.split("<<", 1)
            value = []
            i += 1
            while lines[i] != delimiter:
                value.append(lines[i])
                i += 1
            out[name] = "\n".join(value)
        elif "=" in line:
            name, value_ = line.split("=", 1)
            out[name] = value_
        i += 1
    return out


def _run(
    tmp_path: Path, vault: str | None, inputs: dict[str, str] | None = None, **env: str
) -> tuple[subprocess.CompletedProcess[str], dict[str, str], dict[str, str]]:
    step = _step()
    values = {**_inputs(), **(inputs or {})}
    step_env = {
        name: value.replace("${{ inputs.", "").replace(" }}", "")
        for name, value in step["env"].items()
    }
    github_env = tmp_path / "env"
    github_output = tmp_path / "output"
    github_env.write_text("")
    github_output.write_text("")
    full_env = {
        "PATH": os.environ["PATH"],
        "GITHUB_ENV": str(github_env),
        "GITHUB_OUTPUT": str(github_output),
        "GITHUB_RUN_ID": "4242",
        "GITHUB_RUN_ATTEMPT": "2",
        **{name: values[source] for name, source in step_env.items()},
        **env,
    }
    if vault is not None:
        full_env.setdefault("VAULT_ADDR", vault)
        full_env.setdefault("VAULT_TOKEN", TOKEN)
    bash = shutil.which("bash")
    assert bash
    result = subprocess.run(
        [bash, "-e", "-c", step["run"]], env=full_env, capture_output=True, text=True, check=False
    )
    return (
        result,
        _parse_env_file(github_env.read_text()),
        _parse_env_file(github_output.read_text()),
    )


def test_exports_key_session_and_claude_settings(tmp_path: Path, vault: str) -> None:
    result, env, output = _run(tmp_path, vault, {"model": "ollama/deepseek-v4.1-flash"})
    assert result.returncode == 0, result.stderr
    assert env == {
        "AGENTGATEWAY_TOKEN": KEY,
        "ANTHROPIC_API_KEY": KEY,
        "ANTHROPIC_AUTH_TOKEN": KEY,
        "ANTHROPIC_BASE_URL": "https://agentgateway.lab.orangecluster.nl/anthropic",
        "AGENTGATEWAY_SESSION_ID": "github-4242-2",
        "ANTHROPIC_MODEL": "ollama/deepseek-v4.1-flash",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": "ollama/deepseek-v4.1-flash",
        "ANTHROPIC_SMALL_FAST_MODEL": "ollama/deepseek-v4.1-flash",
        "ANTHROPIC_CUSTOM_HEADERS": f"{HEADER}: github-4242-2",
    }
    assert output == {"session-id": "github-4242-2"}


def test_key_is_masked_and_never_printed_otherwise(tmp_path: Path, vault: str) -> None:
    result, _, _ = _run(tmp_path, vault)
    assert result.returncode == 0, result.stderr
    printed = result.stdout.splitlines()
    assert f"::add-mask::{KEY}" in printed
    assert [line for line in printed if KEY in line] == [f"::add-mask::{KEY}"]
    assert KEY not in result.stderr


def test_no_model_sets_no_model(tmp_path: Path, vault: str) -> None:
    result, env, _ = _run(tmp_path, vault)
    assert result.returncode == 0, result.stderr
    assert not {
        "ANTHROPIC_MODEL",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL",
        "ANTHROPIC_SMALL_FAST_MODEL",
    } & set(env)


def test_named_caller_and_session(tmp_path: Path, vault: str) -> None:
    _Vault.keys["other"] = "eyJ.other.sig"
    result, env, output = _run(tmp_path, vault, {"caller": "other", "session-id": "s-1"})
    assert result.returncode == 0, result.stderr
    assert env["AGENTGATEWAY_TOKEN"] == "eyJ.other.sig"
    assert env["ANTHROPIC_CUSTOM_HEADERS"] == f"{HEADER}: s-1"
    assert output == {"session-id": "s-1"}


def test_keeps_other_headers_and_replaces_an_older_session(tmp_path: Path, vault: str) -> None:
    existing = f"x-team: lab\n{HEADER}: old\nx-other: 1"
    result, env, _ = _run(tmp_path, vault, ANTHROPIC_CUSTOM_HEADERS=existing)
    assert result.returncode == 0, result.stderr
    assert env["ANTHROPIC_CUSTOM_HEADERS"].split("\n") == [
        "x-team: lab",
        "x-other: 1",
        f"{HEADER}: github-4242-2",
    ]


def test_fails_without_vault_token(tmp_path: Path) -> None:
    result, env, _ = _run(tmp_path, None, VAULT_ADDR="http://127.0.0.1:9")
    assert result.returncode != 0
    assert "lab-auth" in result.stderr
    assert env == {}


def test_fails_when_vault_refuses(tmp_path: Path, vault: str) -> None:
    result, env, _ = _run(tmp_path, vault, {"caller": "not-mine"})
    assert result.returncode != 0
    assert "::error::Vault refused the agentgateway token of not-mine" in result.stdout
    assert env == {}
