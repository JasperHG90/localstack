"""memex is gone: only the history kept as written still names it.

Kept on purpose, each for a reason other than "memex still runs":
- `.loop/` is the loop harness's ledger, never edited by hand.
- Decision records are kept as written; ADR 0036 records the removal, and
  `.okf/decisions/index.md` repeats their descriptions.
- `.okf/components/memex.md` stays as a deprecated page because ADR 0018 links
  to it, and kmctl generates its entry in `.okf/components/index.md`.
- `.okf/log.md` keeps its past entries; new lines, and kmctl's summary acks
  in `.okf/.acks/`, may cite ADR 0036 by its file name.
- The terraform-file-layout rule quotes `memex_oidc.tf` as a file that existed
  when it measured the failure it describes.
"""

import subprocess
from pathlib import Path

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
THIS_FILE = "cli/tests/test_no_memex.py"
# The last commit before the removal: log lines it held are history.
BASE = "c7e1a695"
KEPT_FILES = {
    THIS_FILE,
    ".okf/components/memex.md",
    ".okf/decisions/index.md",
    ".okf/decisions/0005-postgres-credentials-come-from-vaults-database-engine.md",
    ".okf/decisions/0006-each-converted-job-gets-its-own-vault-jwt-role.md",
    ".okf/decisions/0011-login-mfa-enforcement-names-the-userpass-mount.md",
    ".okf/decisions/0018-remove-minio.md",
    ".okf/decisions/0029-bifrost-routes-by-complexity-for-one-virtual-key-and-adds-jev.md",
    ".okf/decisions/0036-remove-memex.md",
}


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, check=True, text=True
    ).stdout


def _tracked() -> list[str]:
    return [name for name in _git("ls-files", "-z").split("\0") if name]


def _past_log_lines() -> set[str]:
    return set(_git("show", f"{BASE}:.okf/log.md").splitlines())


def _kept_line(name: str, line: str, past_log: set[str]) -> bool:
    if name == ".okf/components/index.md":
        return line.startswith("* [memex") and "(memex.md)" in line
    if name == ".claude/rules/terraform-file-layout.md":
        return "`memex_oidc.tf`" in line
    if name == ".okf/log.md":
        return line in past_log or "0036-remove-memex" in line
    if name.startswith(".okf/.acks/"):
        # kmctl writes these, naming each concept the summary was checked against.
        return "decisions/0036-remove-memex" in line
    return False


def _offenders() -> list[str]:
    past_log = _past_log_lines()
    found = []
    for name in _tracked():
        if name.startswith(".loop/") or name in KEPT_FILES:
            continue
        path = REPO_ROOT / name
        if not path.is_file():
            continue
        if "memex" in name.lower():
            found.append(f"{name}: the path names memex")
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if "memex" in line.lower() and not _kept_line(name, line, past_log):
                found.append(f"{name}:{number}: {line.strip()[:100]}")
    return found


def test_no_memex_outside_the_kept_history() -> None:
    offenders = _offenders()
    assert offenders == [], "memex is still named in:\n" + "\n".join(offenders)


def test_memex_jobspec_is_deleted() -> None:
    services = REPO_ROOT / "deployments" / "applications" / "services"
    assert not (services / "memex.hcl").exists()
    assert not (services / "memex").exists()


def test_the_scan_reads_the_kept_files() -> None:
    """Guard against a scan that silently reads nothing: the files it keeps
    are tracked and do name memex."""
    tracked = set(_tracked())
    for name in (".okf/components/memex.md", ".claude/rules/terraform-file-layout.md"):
        assert name in tracked
        assert "memex" in (REPO_ROOT / name).read_text().lower()
    assert any("memex" in line.lower() for line in _past_log_lines())
