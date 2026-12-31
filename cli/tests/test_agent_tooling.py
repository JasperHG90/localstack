"""APM installs every rule, skill and subagent this repository uses; aim is gone.

The installed copies under .claude/ are gitignored, so these tests read what
is committed: apm.yml, the install recipes and the docs.
"""

import hashlib
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from localstack_cli.versions import resolve_repo_root

SKILLS = [
    "manifesto",
    "deep-explain",
    "doc-write",
    "python-review",
    "readme-creator",
    "release",
    "generate-art",
    "remove-image-background",
    "agent-creator",
    "rule-creator",
    "adhd",
    "bencium-impact-designer",
]
APM_RULES = [
    "adversarial-reviews",
    "pre-existing-issues",
    "prek-code-quality",
    "python-testing",
    "uv-installer",
    "plain-language",
]
SUBAGENTS = ["adversarial-reviewer", "feature-planner"]
# sha256 of the copy aim installed from athola/claude-night-market at b226e39.
SLOP_SCAN_SHA256 = "ccce6d06e1707ea75cc0c25a3a06f163b4faa778b4d9b6d9833681cabd74c486"
# In this repository, so its content is pinned by the commit.
LAB_AGENTS = "./packages/lab-agents"
INSTALLER_PATHS = [
    ".agents/skills/adhd/SKILL.md",
    ".mcp.json",
    "apm.lock.yaml",
    ".claude/rules/okf-bundle.md",
    ".loop/plans/aim-to-apm.md",
]


def root() -> Path:
    return resolve_repo_root()


def apm_dependencies() -> list[str]:
    manifest = yaml.safe_load((root() / "apm.yml").read_text())
    deps = manifest["dependencies"]["apm"]
    return [
        d if isinstance(d, str) else f"{d['git']}/{d.get('path', '')}#{d.get('ref', '')}"
        for d in deps
    ]


def recipe(name: str) -> str:
    """The body of one justfile recipe: its header line up to the next blank line."""
    text = (root() / "justfile").read_text()
    match = re.search(rf"^{re.escape(name)}:.*?(?=^\S|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"justfile has no {name} recipe"
    return match.group(0)


def test_aim_is_gone() -> None:
    assert not (root() / "aim.toml").exists()
    assert not (root() / "aim.lock.toml").exists()
    agents_md = (root() / "AGENTS.md").read_text()
    assert "aim:" not in agents_md
    assert "agent-integrations-manager" not in agents_md
    claude_md = root() / "CLAUDE.md"
    assert claude_md.is_symlink()
    assert claude_md.resolve() == (root() / "AGENTS.md").resolve()


@pytest.mark.parametrize(
    "path",
    [f"/{s}#" for s in SKILLS]
    + [f"/rules/{r}.instructions.md#" for r in APM_RULES]
    + [f"/agents/{a}.agent.md#" for a in SUBAGENTS],
)
def test_apm_declares_the_tooling(path: str) -> None:
    assert any(path in dep for dep in apm_dependencies()), (
        f"apm.yml has no dependency ending {path}"
    )


def test_apm_declares_the_tooling_pinned() -> None:
    remote = [dep for dep in apm_dependencies() if dep != LAB_AGENTS]
    unpinned = [dep for dep in remote if not re.search(r"#[\w.-]+$", dep)]
    assert unpinned == []


def test_apm_installs_the_lab_agents_package() -> None:
    """A stale lock makes `just kmctl-install-frozen` refuse: run `just kmctl-install`."""
    assert LAB_AGENTS in apm_dependencies()
    lock = yaml.safe_load((root() / "apm.lock.yaml").read_text())
    [entry] = [dep for dep in lock["dependencies"] if dep.get("local_path") == LAB_AGENTS]
    skill = root() / "packages" / "lab-agents" / ".apm" / "skills" / "ask-agent"
    for name in ["SKILL.md", "ask_agent.py"]:
        digest = hashlib.sha256((skill / name).read_bytes()).hexdigest()
        locked = entry["deployed_file_hashes"][f".claude/skills/ask-agent/{name}"]
        assert locked == f"sha256:{digest}", f"{name} changed since the last install"


def test_ask_hermes_is_gone() -> None:
    """The ask-agent skill took its place."""
    old = root() / ".claude" / "skills" / "ask-hermes"
    assert not (old / "SKILL.md").exists()
    assert not (old / "ask_hermes.py").exists()
    this_test = Path(__file__).resolve().relative_to(root().resolve())
    found = subprocess.run(
        ["git", "grep", "-lE", "ask[-_]hermes", "--", ".", ":!.loop", f":!{this_test}"],
        cwd=root(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.returncode == 1, found.stdout + found.stderr


@pytest.mark.parametrize("path", ["apm.yml", ".mcp.json"])
def test_mcp_servers_are_dropped(path: str) -> None:
    text = (root() / path).read_text().lower()
    assert "drawio" not in text
    assert "excalidraw" not in text


def test_slop_scan_is_vendored() -> None:
    rule = root() / ".claude" / "rules" / "slop-scan-for-docs.md"
    assert hashlib.sha256(rule.read_bytes()).hexdigest() == SLOP_SCAN_SHA256
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", str(rule.relative_to(root()))], cwd=root(), check=False
    )
    assert ignored.returncode == 1, "slop-scan-for-docs.md is gitignored"


def test_opencode_is_gone() -> None:
    """kmctl v1.0.0 dropped OpenCode, so nothing installs or copies files for it."""
    tracked = subprocess.run(
        ["git", "ls-files", ".opencode", "opencode.json"],
        cwd=root(),
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert tracked == ""
    for name in ["kmctl-install", "kmctl-install-frozen"]:
        assert "opencode" not in recipe(name), f"{name} still writes OpenCode files"


@pytest.mark.parametrize("path", INSTALLER_PATHS)
def test_installer_owns_its_files(path: str) -> None:
    config = yaml.safe_load((root() / ".pre-commit-config.yaml").read_text())
    assert re.search(config["exclude"], path), f"pre-commit would rewrite {path}"


def kmctl_section() -> str:
    readme = (root() / "README.md").read_text()
    match = re.search(
        r"^## Knowledge management with kmctl\n(.*?)(?=^## )", readme, re.MULTILINE | re.DOTALL
    )
    assert match is not None
    return match.group(1)


def test_readme_documents_the_caveman_install() -> None:
    section = kmctl_section()
    assert "claude plugin marketplace add juliusbrussee/caveman" in section
    assert "claude plugin install caveman@caveman" in section


def test_readme_names_the_real_recipes() -> None:
    section = kmctl_section()
    assert re.findall(r"just (?:install|init|check)(?![\w-])", section) == []
    recipes = set(
        re.findall(r"^([\w-]+)(?: [^:=]*)?:(?!=)", (root() / "justfile").read_text(), re.MULTILINE)
    )
    for name in re.findall(r"`just ([\w-]+)`", section):
        assert name in recipes, f"README names just {name}, which the justfile does not define"


def test_ci_runs_the_pinned_kmctl() -> None:
    """copier writes ci.yml, not this repo's ci.yaml, so an upgrade never bumps this pin."""
    ref = re.search(r'^kmctl_ref := "([^"]+)"', (root() / "justfile").read_text(), re.MULTILINE)
    assert ref is not None
    ci = (root() / ".github" / "workflows" / "ci.yaml").read_text()
    # The knowledge job and the suggest job.
    assert re.findall(r"uses: JasperHG90/kmctl@(\S+)", ci) == [ref.group(1)] * 2
    assert "mode: suggest" in ci
