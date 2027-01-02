"""Hermes works under the loop: the plugin on the Mac, loopctl in the sandbox's image, and what
Hermes is told about it. What gVisor and Hermes 1.1.2 themselves do was measured:
spikes hermes-runs-the-loop/1 to 4.
"""

import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, REPO_ROOT, SERVICES, _block
from tests.test_hermes_on_macbook import (
    LOOP_PARTS,
    RUNTIME,
    config,
    config_step,
    filled_yaml,
    flags,
    literal,
    loop_plugin,
    role_tasks,
    role_variables,
)

SKILL = SERVICES / "hermes" / "skills" / "devops" / "run-the-loop" / "SKILL.md"
COMPONENT = REPO_ROOT / ".okf" / "components" / "hermes.md"


def profile(name: str) -> dict[str, Any]:
    given = {"runtime_host": "127.0.0.1", "runtime_ssh_port": "2223"}
    loaded: dict[str, Any] = yaml.safe_load(filled_yaml(f"{name}_profile.yaml", given))
    return loaded


def instructions() -> list[str]:
    """The Dockerfile's instructions, each on one line and without comments."""
    lines = (RUNTIME / "Dockerfile").read_text().splitlines()
    text = "\n".join(line for line in lines if not line.startswith("#"))
    return [line for line in text.replace("\\\n", " ").splitlines() if line.strip()]


def paragraphs(path: Path) -> list[str]:
    return re.split(r"\n\s*\n|\n(?=- )", path.read_text())


# --- the plugin on the Mac


def test_the_config_step_links_the_plugin(tmp_path: Path) -> None:
    data, _ = config_step(tmp_path)
    installed = data / "plugins" / "loop-harness"
    assert (installed / "plugin.yaml").read_text() == "name: loop-harness\n"
    for part in ("skills", "agents"):
        assert (installed.resolve().parent / part).is_dir(), part


@pytest.mark.parametrize("missing", LOOP_PARTS)
def test_the_config_step_fails_without_the_plugins_files(tmp_path: Path, missing: str) -> None:
    loop_plugin(tmp_path / "loop", tuple(part for part in LOOP_PARTS if part != missing))
    with pytest.raises(subprocess.CalledProcessError) as failed:
        config_step(tmp_path)
    assert "just macbook" in failed.value.stderr
    assert not (tmp_path / "data" / "config.yaml").exists()


def test_the_role_copies_the_plugin_where_the_job_reads_it() -> None:
    variables = role_variables()

    def filled(text: str, item: str = "") -> str:
        for name, value in (variables | {"item": item}).items():
            text = text.replace(f"{{{{ {name} }}}}", str(value))
        return text

    [copy] = [
        task
        for task in role_tasks()
        if "macos_hermes_loop_dir" in str(task.get("ansible.builtin.copy", ""))
    ]
    given = copy["ansible.builtin.copy"]
    assert not given.get("remote_src")
    assert sorted(copy["loop"]) == sorted(LOOP_PARTS)
    for part in copy["loop"]:
        # Without a last slash Ansible copies the folder itself, and not only what is in it.
        assert filled(given["src"], part).endswith(f"/plugin/{part}")
    assert filled(given["dest"]).rstrip("/") == literal("hermes_loop_plugin")

    [fetch] = [t for t in role_tasks() if "macos_hermes_loop_commit" in str(t)]
    assert fetch["delegate_to"] == "localhost"
    assert fetch["become"] is False


def test_only_the_main_profile_enables_the_plugin(tmp_path: Path) -> None:
    data, _ = config_step(tmp_path)
    plugins = yaml.safe_load((data / "config.yaml").read_text())["plugins"]
    assert "loop-harness" in plugins["enabled"]
    assert "loop-harness" not in plugins["disabled"]
    for name in ("triage", "ship"):
        assert "loop-harness" not in profile(name)["plugins"]["enabled"]
        assert not (data / "profiles" / name / "plugins" / "loop-harness").exists()


# --- the server in the sandbox


def test_the_server_runs_in_the_sandbox_over_ssh() -> None:
    terminal, server = config()["terminal"], config()["mcp_servers"]["loopctl"]
    args = server["args"]
    assert server["enabled"] is True
    assert server["command"] == "ssh"
    assert flags(args, "-p") == [str(terminal["ssh_port"])]
    assert flags(args, "-i") == [terminal["ssh_key"]]
    assert args[-3:-1] == ["--", f"{terminal['ssh_user']}@{terminal['ssh_host']}"]
    assert args[-1] == f"cd {terminal['cwd']} && exec loopctl mcp --host hermes"
    # Not over Hermes's shared connection, which closes when a chat is idle.
    assert {"ControlMaster=no", "ControlPath=none", "BatchMode=yes"} <= set(flags(args, "-o"))


def test_the_server_waits_for_the_operator() -> None:
    server = config()["mcp_servers"]["loopctl"]
    assert server["timeout"] == 7200
    assert server["elicitation"]["timeout"] == 7000
    assert 90 < config()["agent"]["clarify_timeout"] < 3600


def test_only_telegram_gets_the_server() -> None:
    toolsets = config()["platform_toolsets"]
    assert [name for name, given in toolsets.items() if "loopctl" in given] == ["telegram"]
    # A list that names no server gets all of them.
    for name in ("email", "a2a"):
        assert "github" in toolsets[name]
    for route in config()["gateway"]["platforms"]["webhook"]["extra"]["routes"].values():
        assert "loopctl" not in route.get("toolsets", [])
    for name in ("triage", "ship"):
        assert "loopctl" not in profile(name).get("mcp_servers", {})


# --- the image


def test_the_image_installs_loopctl_out_of_the_agents_reach() -> None:
    lines = instructions()
    [install] = [line for line in lines if "uv tool install" in line and "loop_harness" in line]
    folders = dict(re.findall(r"(UV_(?:TOOL|PYTHON_INSTALL|TOOL_BIN)_DIR)=(\S+)", install))
    assert set(folders) == {"UV_TOOL_DIR", "UV_PYTHON_INSTALL_DIR", "UV_TOOL_BIN_DIR"}
    assert all(path.startswith(("/opt/uv/", "/usr/local/")) for path in folders.values())
    assert f"{folders['UV_TOOL_DIR']}/.lock" in install
    assert not any(line.startswith("USER") for line in lines)
    checked = install[install.index("uv tool install") :]
    assert re.search(r"setpriv --reuid=10000 .*loopctl --version", checked)


def test_the_image_has_the_machine_file() -> None:
    [line] = [line for line in instructions() if "/etc/loopctl/machine.toml" in line]
    found = re.search(r"printf '([^']+)' +> /etc/loopctl/machine\.toml", line)
    assert found
    assert tomllib.loads(found[1].replace("\\n", "\n")) == {
        "agent": "hermes",
        "land_prefix": "hermes/land/",
    }
    assert "chmod 755 /etc/loopctl " in line
    assert "chmod 644 /etc/loopctl/machine.toml" in line
    assert "chown" not in line


def test_only_root_can_write_the_images_scripts() -> None:
    """The checkout's modes reach the image with a plain COPY, and root runs start.sh."""
    for name, mode in (("start.sh", "755"), ("browse", "755"), ("sshd_config", "644")):
        [line] = [x for x in instructions() if re.match(rf"COPY .*\b{re.escape(name)} /", x)]
        assert f"--chmod={mode} " in line, name
        assert "--chown" not in line, name


def recipe(name: str) -> str:
    """A variable of the image's justfile, as just works it out."""
    ran = subprocess.run(
        ["just", "--evaluate", name], cwd=RUNTIME, check=True, capture_output=True, text=True
    )
    return ran.stdout.strip()


def test_one_harness_release_everywhere() -> None:
    variables = role_variables()
    commit, version = variables["macos_hermes_loop_commit"], variables["macos_hermes_loop_version"]
    assert re.fullmatch(r"[0-9a-f]{40}", commit)
    assert version == "4.4.1"
    assert (recipe("_loop_commit"), recipe("_loop_version")) == (commit, version)
    devcontainer = (REPO_ROOT / ".devcontainer" / "Dockerfile").read_text()
    assert re.findall(r"loop-engineering-harness\.git@(\w+)", devcontainer) == [commit]
    assert literal("hermes_loop_plugin").endswith(f"-{version}")


def test_both_sandboxes_run_the_new_image() -> None:
    services = (APPS / "services.tf").read_text()
    tags = [
        re.findall(r'version\s+= "([^"]+)"', _block(services, f'"nomad_job" "{name}" {{'))[0]
        for name in ("hermes_runtime", "hermes_ship_runtime")
    ]
    assert tags[0] == tags[1] != "0.1.5"


# --- what Hermes and people are told


def test_the_skill_names_the_loop_commands() -> None:
    _, front, body = SKILL.read_text().split("---\n", 2)
    described = yaml.safe_load(front)
    assert described["name"] == "run-the-loop"
    assert described["description"]
    for needed in (
        "loop-state",
        ".loop/config.toml",
        "loopctl state pull",
        "loopctl state push",
        "loop-harness:init-loop",
        'land = "pr"',
    ):
        assert needed in body, needed


def says(path: Path, *words: str) -> bool:
    return any(all(word in " ".join(text.split()) for word in words) for text in paragraphs(path))


def test_hermes_is_told_when_it_cannot_commit() -> None:
    soul = SERVICES / "hermes" / "SOUL.md"
    assert says(soul, ".loop/", "commit", "green stamp")
    assert "run-the-loop" in soul.read_text()


def test_the_component_page_states_the_limits() -> None:
    assert says(COMPONENT, ".loop/", "commit", "green stamp")
    assert says(COMPONENT, "loop-harness", "background process")
