"""Hermes has kmctl: the command and its tools in the sandbox's image, its two skills on the Mac."""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

from tests.test_agentgateway import SERVICES
from tests.test_hermes_loop import COMPONENT, instructions, profile, says
from tests.test_hermes_on_macbook import (
    config,
    config_step,
    kmctl_plugin,
    literal,
    role_variables,
)

REPOSITORY = "https://github.com/JasperHG90/kmctl"
COMMIT = "d0a94d5ba9b266f221f4b7f6575d1a2806c9acde"
PLUGIN = "packages/kmctl/apm"


def test_the_image_installs_kmctl_out_of_the_agents_reach() -> None:
    lines = instructions()
    [install] = [line for line in lines if "uv tool install" in line and "kmctl" in line]
    assert f'"git+{REPOSITORY}@{COMMIT}#subdirectory=packages/kmctl"' in install
    folders = dict(re.findall(r"(UV_(?:TOOL|PYTHON_INSTALL|TOOL_BIN)_DIR)=(\S+)", install))
    assert set(folders) == {"UV_TOOL_DIR", "UV_PYTHON_INSTALL_DIR", "UV_TOOL_BIN_DIR"}
    assert all(path.startswith(("/opt/uv/", "/usr/local/")) for path in folders.values())
    assert not any(line.startswith("USER") for line in lines)
    after = "\n".join(lines).rpartition("uv tool install")[2]
    assert f"rm -rf {folders['UV_TOOL_DIR']}/.lock" in after
    checked = install[install.index("uv tool install") :]
    assert re.search(r"setpriv --reuid=10000 .*kmctl --version", checked)


def test_the_role_fetches_the_same_kmctl_where_the_job_reads_it(tmp_path: Path) -> None:
    variables = role_variables()
    sources = variables["macos_hermes_sources"]
    # Build steps read the first two by position.
    assert [source["name"] for source in sources[:2]] == ["src", "whisper.cpp"]
    [kmctl] = [source for source in sources if source["url"] == REPOSITORY]
    assert kmctl["commit"] == COMMIT
    fetched = f"{variables['macos_hermes_dir']}/{kmctl['name']}"
    assert fetched == f"{literal('hermes_install')}/kmctl"
    data, _ = config_step(tmp_path)
    linked = (data / "plugins" / "kmctl").readlink()
    assert linked == tmp_path / "install" / kmctl["name"] / PLUGIN


def test_only_the_main_profile_gets_the_plugin(tmp_path: Path) -> None:
    data, _ = config_step(tmp_path)
    assert (data / "plugins" / "kmctl" / "plugin.yaml").read_text() == "name: kmctl\n"
    plugins = yaml.safe_load((data / "config.yaml").read_text())["plugins"]
    assert "kmctl" in plugins["enabled"]
    assert "kmctl" not in plugins["disabled"]
    for name in ("triage", "ship"):
        assert "kmctl" not in profile(name)["plugins"]["enabled"]
        assert not (data / "profiles" / name / "plugins" / "kmctl").exists()


def test_the_config_step_fails_without_kmctls_files(tmp_path: Path) -> None:
    for case in ("without", "with"):
        (tmp_path / case).mkdir()
    (tmp_path / "without" / "install").mkdir()
    with pytest.raises(subprocess.CalledProcessError) as failed:
        config_step(tmp_path / "without")
    assert "kmctl" in failed.value.stderr
    assert "just macbook" in failed.value.stderr
    assert not (tmp_path / "without" / "data" / "config.yaml").exists()

    kmctl_plugin(tmp_path / "with" / "install")
    data, _ = config_step(tmp_path / "with")
    assert (data / "config.yaml").is_file()


def test_the_server_runs_in_the_sandbox_over_ssh() -> None:
    servers = config()["mcp_servers"]
    kmctl, loopctl = servers["kmctl"], servers["loopctl"]
    assert kmctl["enabled"] is True
    assert (kmctl["command"], kmctl["protocol"]) == (loopctl["command"], loopctl["protocol"])
    assert kmctl["args"][:-1] == loopctl["args"][:-1]
    # kmctl runs the release that the folder it starts in pins, and /opt/data pins none.
    assert kmctl["args"][-1] == "cd /opt/data && exec kmctl mcp"


def test_the_server_waits_for_the_operator() -> None:
    server = config()["mcp_servers"]["kmctl"]
    waits = (
        server["timeout"],
        server["elicitation"]["timeout"],
        config()["agent"]["clarify_timeout"],
    )
    assert waits[0] > waits[1] > waits[2]


def test_only_telegram_gets_the_server() -> None:
    toolsets = config()["platform_toolsets"]
    assert [name for name, given in toolsets.items() if "kmctl" in given] == ["telegram"]
    # A list that names no server gets all of them.
    for name in ("email", "a2a"):
        assert "github" in toolsets[name]
    for route in config()["gateway"]["platforms"]["webhook"]["extra"]["routes"].values():
        assert "kmctl" not in route.get("toolsets", [])
    for name in ("triage", "ship"):
        assert "kmctl" not in profile(name).get("mcp_servers", {})


def test_hermes_and_people_are_told_about_the_briefing() -> None:
    assert says(SERVICES / "hermes" / "SOUL.md", "`kmctl briefing`", ".okf/")
    assert says(COMPONENT, "kmctl", "briefing", ".okf/", "silent")
