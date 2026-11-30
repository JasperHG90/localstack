"""ov-carry-over is gone: only the history kept as written still names it.

Kept on purpose, each for a reason other than "the carry-over still runs":
- `.loop/` is the loop harness's ledger, never edited by hand.
- Decision records are kept as written; ADR 0022 records why the carry-over
  ran, and `.okf/decisions/index.md` repeats its title and file name.
- `.okf/handoffs/` are notes from past sessions, kept as written.
- `.okf/log.md` keeps the lines it held before the removal.
- A live page may still link to ADR 0022, whose file name says carry-over.
"""

import re
import subprocess
from pathlib import Path

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
THIS_FILE = "cli/tests/test_no_ov_carry_over.py"
# The last commit before the removal: log lines it held are history.
BASE = "08957d0a"
KEPT_PREFIXES = (".loop/", ".okf/decisions/", ".okf/handoffs/")
ADR_0022 = "decisions/0022-openviking-carry-over-copies-storage-and-re-indexes.md"
TERM = re.compile(r"carry[-_ ]over", re.IGNORECASE)
DELETED = (
    "deployments/applications/services/ov-carry-over.hcl",
    "scripts/ov_carry_over.py",
    "cli/tests/test_ov_carry_over.py",
    "cli/tests/fixtures/fake_rclone.py",
)


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, check=True, text=True
    ).stdout


def _tracked() -> list[str]:
    return [name for name in _git("ls-files", "-z").split("\0") if name]


def _past_log_lines() -> set[str]:
    return set(_git("show", f"{BASE}:.okf/log.md").splitlines())


def _offending(line: str) -> bool:
    return bool(TERM.search(line.replace(ADR_0022, "")))


def _offenders() -> list[str]:
    past_log = _past_log_lines()
    found = []
    for name in _tracked():
        if name == THIS_FILE or name.startswith(KEPT_PREFIXES):
            continue
        path = REPO_ROOT / name
        if not path.is_file():
            continue
        if TERM.search(name):
            found.append(f"{name}: the path names the carry-over")
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if name == ".okf/log.md" and line in past_log:
                continue
            if _offending(line):
                found.append(f"{name}:{number}: {line.strip()[:100]}")
    return found


def test_no_carry_over_outside_the_kept_history() -> None:
    offenders = _offenders()
    assert offenders == [], "the carry-over is still named in:\n" + "\n".join(offenders)


def test_carry_over_files_are_deleted() -> None:
    for name in DELETED:
        assert not (REPO_ROOT / name).exists(), f"{name} still exists"


def test_a_link_to_adr_0022_is_the_only_allowed_mention() -> None:
    assert not _offending(f"see [ADR 0022](/{ADR_0022}).")
    assert _offending(f"the carry-over ran ([ADR 0022](/{ADR_0022})).")
    assert _offending("Carry Over the trees")


def test_the_scan_reads_the_kept_files() -> None:
    """Guard against a scan that silently reads nothing: the files it keeps
    are tracked and do name the carry-over."""
    tracked = set(_tracked())
    adr = f".okf/{ADR_0022}"
    assert adr in tracked
    assert TERM.search((REPO_ROOT / adr).read_text())
    assert any(TERM.search(line) for line in _past_log_lines())
    assert ".okf/log.md" in tracked
    log = (REPO_ROOT / ".okf/log.md").read_text().splitlines()
    assert any(TERM.search(line) and line in _past_log_lines() for line in log)
