"""scripts/pre_commit.sh hands prek every file the next commit could hold.

`prek run --all-files` reads git's index, so a new file nobody has staged yet
skips every hook and fails only at commit. Eval row r1 of loop ticket
`pre-commit-untracked`.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "pre_commit.sh"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def received(tmp_path: Path) -> list[str]:
    """Run the script in a scratch repo with a stub prek; return the args prek got."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, repo / "scripts" / "pre_commit.sh")
    (repo / "scripts" / "seed_worktree.sh").write_text("#!/usr/bin/env bash\n")
    (repo / ".gitignore").write_text("ignored.py\n")
    (repo / "tracked.py").write_text("x = 1\n")
    (repo / "deleted.py").write_text("y = 2\n")
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")
    (repo / "deleted.py").unlink()
    (repo / "untracked.py").write_text("z = 3\n")
    (repo / "ignored.py").write_text("w = 4\n")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "prek-args"
    stub = bin_dir / "prek"
    stub.write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > {log}\n')
    stub.chmod(0o755)

    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    subprocess.run(["bash", "scripts/pre_commit.sh"], cwd=repo, env=env, check=True)
    return log.read_text().splitlines()


def test_untracked_file_is_checked(received: list[str]) -> None:
    assert "untracked.py" in received, "a new, unstaged file skips every hook"
    assert "tracked.py" in received


def test_ignored_and_deleted_files_are_not_passed(received: list[str]) -> None:
    assert "ignored.py" not in received
    assert "deleted.py" not in received


def test_does_not_use_all_files(received: list[str]) -> None:
    assert "--all-files" not in received
    assert received[:2] == ["run", "--files"]
