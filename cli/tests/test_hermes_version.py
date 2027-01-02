"""Drift tests: Hermes's base, its OpenViking plugin and its config move together.

v0.22 moved the OpenViking memory provider out of the base image, and turned
on pruning of ended sessions; either change slips by silently if the image or
config falls behind (spike:hermes-update/2, /3).
"""

import re
from pathlib import Path
from typing import Any

import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
DOCKERFILE = REPO_ROOT / "applications" / "hermes" / "Dockerfile"
PLUGIN_SHA = "9f150ece247ad683494ab172d738023bd6dc6170"


def test_base_is_v0_23_4() -> None:
    assert re.findall(r"^FROM (\S+)", DOCKERFILE.read_text(), re.M) == [
        "nousresearch/hermes-agent:v0.23.4"
    ]


def test_openviking_plugin_is_copied_in_pinned() -> None:
    text = DOCKERFILE.read_text()
    assert f"ARG OPENVIKING_PLUGIN_SHA={PLUGIN_SHA}" in text
    # The download must use that pin, not a branch.
    assert "codeload.github.com/volcengine/OpenViking/tar.gz/${OPENVIKING_PLUGIN_SHA}" in text
    assert '"OpenViking-${OPENVIKING_PLUGIN_SHA}/examples/hermes-plugin"' in text
    assert "/opt/hermes/plugins/memory/openviking" in text
    assert "examples/hermes-plugin" in text
    assert "version: 2.1.1" in text


def test_openviking_tools_wrapper_is_copied_beside_the_plugin() -> None:
    assert (DOCKERFILE.parent / "openviking_tools" / "__init__.py").is_file()
    assert re.findall(r"^COPY (.+)$", DOCKERFILE.read_text(), re.M) == [
        "openviking_tools /opt/hermes/plugins/memory/openviking_tools"
    ]


def test_the_job_names_one_hermes_version() -> None:
    pins = re.findall(r'hermes_version\s*=\s*"([^"]+)"', (APPS / "services.tf").read_text())
    assert pins == ["1.1.2"]


def test_config_selects_openviking_tools_and_keeps_sessions() -> None:
    hcl = (APPS / "services" / "hermes" / "config.yaml").read_text()
    memory = re.search(r"^memory:\n((?:  .*\n)+)", hcl, re.M)
    assert memory
    assert re.findall(r"^  provider: (.+)$", memory.group(1), re.M) == ['"openviking_tools"']
    # Recall settings would only mislead: the wrapper never recalls.
    assert not re.search(r"^  openviking:|recall_", memory.group(1), re.M)
    sessions = re.search(r"^sessions:\n((?:  .*\n)+)", hcl, re.M)
    assert sessions and "auto_prune: false" in sessions.group(1)


# Toolset names hermes-agent defines in toolsets.py at v0.22.2, v0.23.4 and v1.1.2. Hermes skips an
# unknown name with only a log warning, so a typo here silently strips a
# platform of its tools.
KNOWN_TOOLSETS = frozenset(
    {
        "browser",
        "clarify",
        "code_execution",
        "cronjob",
        "delegation",
        "file",
        "image_gen",
        "memory",
        "search",
        "session_search",
        "skills",
        "terminal",
        "todo",
        "tts",
        "vision",
        "web",
    }
)


def test_platform_toolsets_name_only_known_toolsets() -> None:
    hcl = (APPS / "services" / "hermes" / "config.yaml").read_text()
    block = re.search(r"^platform_toolsets:\n((?:  .*\n)+)", hcl, re.M)
    assert block
    platforms = re.findall(r"^  (\w+):\n((?:    - .*\n)+)", block.group(1), re.M)
    assert {name for name, _ in platforms} == {"a2a", "email", "telegram"}
    for name, entries in platforms:
        toolsets = re.findall(r"^    - (\S+)$", entries, re.M)
        known = KNOWN_TOOLSETS | set(settings()["mcp_servers"])
        assert set(toolsets) <= known, (name, set(toolsets) - known)
        assert "file" in toolsets, name


def settings() -> dict[str, Any]:
    text = (APPS / "services" / "hermes" / "config.yaml").read_text()
    parsed: dict[str, Any] = yaml.safe_load(text.replace("${runtime_ssh_port}", "2222"))
    return parsed


def test_only_telegram_gets_the_chat_tools() -> None:
    config = settings()
    base = {"github", "terminal", "web", "memory", "skills", "file", "cronjob"}
    chat = {"mac", "session_search", "delegation", "todo", "vision", "tts"}
    given = {name: sorted(tools) for name, tools in config["platform_toolsets"].items()}
    assert given == {
        "telegram": sorted(base | chat | {"kmctl", "loopctl"}),
        "email": sorted(base),
        "a2a": sorted(base),
    }
    assert {"browser", "a2a"} <= set(config["agent"]["disabled_toolsets"])


def test_memory_has_twice_the_room() -> None:
    memory = settings()["memory"]
    assert (memory["memory_char_limit"], memory["user_char_limit"]) == (4400, 2750)


def test_skills_name_the_file_toolset_correctly() -> None:
    skills = APPS / "services" / "hermes" / "skills"
    wrong = [str(p) for p in skills.rglob("SKILL.md") if "`files` toolset" in p.read_text()]
    assert wrong == []


def test_apt_installs_jq_but_not_chromium() -> None:
    # v0.23.0 removed agent-browser, the reason chromium was installed; the
    # base ships its own chromium. jq is still missing from the base.
    text = DOCKERFILE.read_text().replace("\\\n", " ")
    installs = re.findall(r"apt-get install ([^&\n]*)", text)
    assert installs
    packages = {word for line in installs for word in line.split() if not word.startswith("-")}
    assert "jq" in packages
    assert "chromium" not in packages


# Browser tools v0.23.0 removed in favour of browser_exec.
REMOVED_BROWSER_TOOLS = (
    "browser_navigate",
    "browser_snapshot",
    "browser_click",
    "browser_type",
    "browser_scroll",
    "browser_back",
    "browser_press",
    "browser_get_images",
    "browser_vision",
    "browser_console",
)


def test_browser_skills_use_the_runtime_browser() -> None:
    hermes = APPS / "services" / "hermes"
    texts = {p: p.read_text() for p in [*hermes.rglob("SKILL.md"), hermes / "SOUL.md"]}
    stale = {
        str(p.relative_to(hermes)): [t for t in REMOVED_BROWSER_TOOLS if t in text]
        for p, text in texts.items()
        if any(t in text for t in REMOVED_BROWSER_TOOLS)
    }
    assert stale == {}
    medium = hermes / "skills" / "productivity" / "medium-reader" / "SKILL.md"
    assert "browse <url>" in texts[medium]


ROLE_DEFAULTS = "bootstrap/roles/macos_hermes/defaults/main.yml"


def test_the_update_keeps_the_limits_and_choices() -> None:
    assert 'hermes_version = "1.1.2"' in (APPS / "services.tf").read_text()
    text = (APPS / "services" / "hermes" / "config.yaml").read_text()
    settings = yaml.safe_load(re.sub(r"\$\{\w+\}", "1", text))
    ours = {
        "ask_analyst",
        "ask_diagnostician",
        "ask_maintainer",
        "github_triage",
        "mac_tools_guard",
    }
    assert ours <= set(settings["plugins"]["enabled"])
    assert {"browser", "a2a"} <= set(settings["agent"]["disabled_toolsets"])
    assert settings["sessions"]["auto_prune"] is False
    assert settings["memory"]["provider"] == "openviking_tools"
    assert settings["terminal"]["backend"] == "ssh"
    with_mac = [name for name, tools in settings["platform_toolsets"].items() if "mac" in tools]
    assert with_mac == ["telegram"]


def test_the_way_back_to_0_23_4_is_written_down() -> None:
    page = (REPO_ROOT / ".okf" / "components" / "hermes.md").read_text()
    [section] = re.findall(r"^## [^\n]*back[^\n]*0\.23\.4\n(.*?)(?=^## )", page, re.M | re.S)
    steps = [
        "nomad job stop hermes",
        "sudo cp -Rcp /opt/nomad/hermes/data-0.23.4 /opt/data",
        "`hermes_version` to 0.23.4",
        "Apply `deployments/applications`",
    ]
    assert [section.index(step) for step in steps] == sorted(section.index(step) for step in steps)
    assert "`state.db` from schema 33 to 35" in section
    assert "just macbook" in section and "MacTools" in section


def test_the_cluster_maintainer_reads_the_macs_version() -> None:
    known = REPO_ROOT / "applications/cluster-maintainer/internal/components/components.yaml"
    [hermes] = [c for c in yaml.safe_load(known.read_text()) if c["name"] == "hermes"]
    [pin] = hermes["pins"]
    assert pin["file"] == ROLE_DEFAULTS
    assert re.findall(pin["pattern"], (REPO_ROOT / ROLE_DEFAULTS).read_text()) == ["1.1.2"]


def test_the_radxa_image_stays_behind() -> None:
    assert re.findall(r"^FROM (\S+)", DOCKERFILE.read_text(), re.M) == [
        "nousresearch/hermes-agent:v0.23.4"
    ]
    role = yaml.safe_load((REPO_ROOT / ROLE_DEFAULTS).read_text())
    assert role["macos_hermes_version"] == "1.1.2"
