"""scripts/push_loop_state.sh: pushes during a commit only, and never stops one."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "push_loop_state.sh"


def run_hook(
    folder: Path, *, exit_code: int = 0, in_commit: bool = True
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run the hook with a stand-in loopctl; return its result and what loopctl saw."""
    calls = folder / "calls"
    calls.touch()
    fake = folder / "loopctl"
    fake.write_text(
        f'#!/bin/sh\necho "$* dir=${{GIT_DIR:-}} index=${{GIT_INDEX_FILE:-}}" >>"{calls}"\n'
        'echo "$LOOPCTL_NETWORK_TIMEOUT $LOOPCTL_LOCK_TIMEOUT $SSH_ASKPASS" '
        f'>"{folder}/limits"\n'
        f"echo 'origin said no'\nexit {exit_code}\n"
    )
    fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "LOOPCTL_"))}
    env["PATH"] = f"{folder}:{env['PATH']}"
    if in_commit:
        env |= {"GIT_INDEX_FILE": "index", "GIT_DIR": "somewhere"}
    done = subprocess.run([SCRIPT], env=env, capture_output=True, text=True, check=False)
    return done, calls.read_text()


def test_a_commit_pushes_the_state_from_the_primary_checkout(tmp_path: Path) -> None:
    done, calls = run_hook(tmp_path)
    assert (done.returncode, done.stdout) == (0, "")
    assert calls == "state push dir= index=\n"


@pytest.mark.parametrize("exit_code", [1, 2, 124])
def test_a_failed_push_is_reported_and_lets_the_commit_go_on(
    tmp_path: Path, exit_code: int
) -> None:
    done, _ = run_hook(tmp_path, exit_code=exit_code)
    assert done.returncode == 0
    assert "loop state is not pushed" in done.stdout
    assert "origin said no" in done.stdout


def test_the_push_cannot_hold_up_a_commit_for_long(tmp_path: Path) -> None:
    run_hook(tmp_path)
    assert (tmp_path / "limits").read_text() == "30 2 false\n"


def test_outside_a_commit_nothing_is_pushed(tmp_path: Path) -> None:
    done, calls = run_hook(tmp_path, in_commit=False)
    assert (done.returncode, calls) == (0, "")
