"""scripts/claude_bifrost_session.sh gives each Claude Code launch a chat-span session.

Loop ticket `llm-spans-identity`. Claude Code sends its own session id only in
`x-claude-code-session-id`, which Bifrost keeps on the root span. The wrapper
adds a fresh `x-bf-dim-traceloop.association.properties.session_id` line to
`ANTHROPIC_CUSTOM_HEADERS`, which Bifrost copies onto the chat span. The
operator installs it on PATH ahead of `claude`, so these tests put it there as
`claude` and a fake `claude` later on PATH.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
WRAPPER = REPO_ROOT / "scripts" / "claude_bifrost_session.sh"
HEADER = "x-bf-dim-traceloop.association.properties.session_id"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

# Records what the real claude would see, one JSON object per launch.
_FAKE_CLAUDE = """#!__PYTHON__
import json, os, sys
with open(os.environ["FAKE_CLAUDE_LOG"], "a") as log:
    log.write(json.dumps({
        "argv": sys.argv[1:],
        "headers": os.environ.get("ANTHROPIC_CUSTOM_HEADERS"),
    }) + "\\n")
"""


class _Launcher:
    def __init__(self, tmp_path: Path) -> None:
        self.wrapped = tmp_path / "wrapped"
        self.real = tmp_path / "real"
        for directory in (self.wrapped, self.real):
            directory.mkdir()
        (self.wrapped / "claude").symlink_to(WRAPPER)
        fake = self.real / "claude"
        fake.write_text(_FAKE_CLAUDE.replace("__PYTHON__", sys.executable))
        fake.chmod(0o755)
        self.log = tmp_path / "launches.jsonl"

    def launch(
        self, *args: str, headers: str | None = None, path: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "PATH": path or f"{self.wrapped}:{self.real}:{os.environ['PATH']}",
            "FAKE_CLAUDE_LOG": str(self.log),
        }
        env.pop("ANTHROPIC_CUSTOM_HEADERS", None)
        if headers is not None:
            env["ANTHROPIC_CUSTOM_HEADERS"] = headers
        return subprocess.run(
            ["claude", *args], env=env, capture_output=True, text=True, timeout=30
        )

    def launches(self) -> list[dict[str, object]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]


@pytest.fixture
def launcher(tmp_path: Path) -> _Launcher:
    return _Launcher(tmp_path)


def _session_lines(headers: object) -> list[str]:
    assert isinstance(headers, str)
    return [line for line in headers.split("\n") if line.startswith(f"{HEADER}:")]


def _session(headers: object) -> str:
    [line] = _session_lines(headers)
    return line.split(":", 1)[1].strip()


def test_wrapper_adds_one_session_line_with_a_uuid(launcher: _Launcher) -> None:
    result = launcher.launch()
    assert result.returncode == 0, result.stderr
    [launch] = launcher.launches()
    assert UUID.fullmatch(_session(launch["headers"]))


def test_wrapper_keeps_headers_already_set(launcher: _Launcher) -> None:
    existing = "x-team: lab\nx-bf-vk: sk-bf-test"
    result = launcher.launch(headers=existing)
    assert result.returncode == 0, result.stderr
    [launch] = launcher.launches()
    headers = launch["headers"]
    assert isinstance(headers, str)
    assert [line for line in headers.split("\n") if line] == [
        "x-team: lab",
        "x-bf-vk: sk-bf-test",
        f"{HEADER}: {_session(headers)}",
    ]


def test_wrapper_replaces_a_session_line_it_inherited(launcher: _Launcher) -> None:
    inherited = f"x-team: lab\n{HEADER}: 00000000-0000-0000-0000-000000000000"
    result = launcher.launch(headers=inherited)
    assert result.returncode == 0, result.stderr
    [launch] = launcher.launches()
    session = _session(launch["headers"])
    assert session != "00000000-0000-0000-0000-000000000000"
    assert UUID.fullmatch(session)


def test_wrapper_gives_each_launch_its_own_session(launcher: _Launcher) -> None:
    for _ in range(2):
        assert launcher.launch().returncode == 0
    first, second = launcher.launches()
    assert _session(first["headers"]) != _session(second["headers"])


def test_wrapper_passes_arguments_through(launcher: _Launcher) -> None:
    args = ("--resume", "two words", "", "--model=opus", "*")
    result = launcher.launch(*args)
    assert result.returncode == 0, result.stderr
    [launch] = launcher.launches()
    assert launch["argv"] == list(args)


def test_wrapper_never_runs_itself_again(launcher: _Launcher) -> None:
    path = f"{launcher.wrapped}:{launcher.wrapped}:{launcher.real}:{os.environ['PATH']}"
    result = launcher.launch(path=path)
    assert result.returncode == 0, result.stderr
    [launch] = launcher.launches()
    assert len(_session_lines(launch["headers"])) == 1


def test_wrapper_fails_when_no_real_claude_is_on_path(launcher: _Launcher) -> None:
    result = launcher.launch(path=f"{launcher.wrapped}:/usr/bin:/bin")
    assert result.returncode != 0
    assert not launcher.launches()
