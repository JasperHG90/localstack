"""Hermes and its runtime on the MacBook: the native job, its proxies, its tunnel, the
firewall and what the playbook installs.

The jobs are rendered with stand-in values by Terraform and parsed by Nomad, both offline.
What macOS and gVisor themselves do was measured: spikes hermes-on-macbook/1 to 5.
"""

import base64
import fnmatch
import functools
import http.client
import http.server
import json
import os
import plistlib
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import jinja2
import pytest
import yaml

from tests.test_agentgateway import APPS, INFRA, REPO_ROOT, SERVICES, _block, _console
from tests.test_macbook_node import inventory

BOOTSTRAP = REPO_ROOT / "bootstrap"
ROLE = BOOTSTRAP / "roles" / "macos_hermes"
RUNTIME = REPO_ROOT / "applications" / "hermes-runtime"
MAC_TOOLS = REPO_ROOT / "applications" / "mac-tools"
TUNNEL_PORTS = (9900, 8644)
OPENVIKING_COMMIT = "9f150ece247ad683494ab172d738023bd6dc6170"
Task = dict[str, Any]


# --- the role


def role_variables() -> dict[str, Any]:
    found: dict[str, Any] = {"ansible_user": "someone", "playbook_dir": BOOTSTRAP / "playbooks"}
    for name, value in yaml.safe_load((ROLE / "defaults" / "main.yml").read_text()).items():
        found[name] = jinja2.Template(value).render(found) if isinstance(value, str) else value
    return found


def role_template(name: str) -> str:
    source = (ROLE / "templates" / name).read_text()
    env = jinja2.Environment(undefined=jinja2.StrictUndefined, keep_trailing_newline=True)
    return env.from_string(source).render(role_variables())


def role_tasks(role: Path = ROLE) -> list[Task]:
    loaded: list[Task] = yaml.safe_load((role / "tasks" / "main.yml").read_text())
    return loaded


# --- the jobs


def literal(name: str) -> str:
    """A string of services.tf, with its references to other locals filled in."""
    services = (APPS / "services.tf").read_text()
    found = re.search(rf'^\s*{name}\s+= "(.*)"$', services, re.M)
    assert found, name
    return re.sub(r"(?<!\$)\$\{local\.(\w+)\}", lambda m: literal(m.group(1)), found.group(1))


def config_yaml() -> str:
    given = {
        "hermes_dashboard_public_url": "https://hermes.test",
        "runtime_host": literal("hermes_runtime_host"),
        "runtime_ssh_port": "2222",
        "hermes_install": literal("hermes_install"),
    }
    return filled_yaml("config.yaml", given)


def filled_yaml(name: str, given: dict[str, str]) -> str:
    text = (SERVICES / "hermes" / name).read_text()
    filled = re.sub(r"(?<!\$)\$\{(\w+)\}", lambda m: given[m.group(1)], text)
    return json.dumps(yaml.safe_load(filled.replace("$${", "${")), indent=1)


def push_branches_variable(default: list[str] | None = None) -> str:
    """The Terraform block of the refs the sandbox may push to, with another default if given."""
    block = _block((APPS / "variables.tf").read_text(), 'variable "hermes_push_branches" {')
    if default is None:
        return block
    changed = re.sub(
        r"^(\s*default\s+= ).*$", lambda m: m[1] + json.dumps(default), block, flags=re.M
    )
    assert changed != block
    return changed


def push_branches(default: list[str] | None = None) -> str:
    """What services.tf makes of that list for the jobspec."""
    services = (APPS / "services.tf").read_text()
    found = re.search(r"^\s*git_push_branches\s+= (.+)$", services, re.M)
    assert found
    with tempfile.TemporaryDirectory() as folder:
        value: str = _console(Path(folder), push_branches_variable(default), found[1])
    return value


def arguments(name: str) -> dict[str, Any]:
    """What services.tf passes to a jobspec: its literals, and stand-ins for the rest."""
    source = (SERVICES / f"{name}.hcl").read_text()
    given: dict[str, Any] = {
        key: f"stand-in-{key}" for key in re.findall(r"(?<!\$)\$\{(\w+)\}", source)
    }
    resource = f'resource "nomad_job" "{name.replace("-", "_")}" {{'
    block = _block((APPS / "services.tf").read_text(), resource)
    for key, text in re.findall(r"^\s*(\w+)\s+= (.+)$", block, re.M):
        if quoted := re.fullmatch(r'"((?:[^"$]|\$\$\{)*)"', text):
            given[key] = quoted.group(1).replace("$${", "${")
        elif text.isdigit():
            given[key] = text
    if name == "hermes":
        files = SERVICES / "hermes"
        given |= {
            "hermes_install": literal("hermes_install"),
            "hermes_loop_plugin": literal("hermes_loop_plugin"),
            "agentgateway_domain": literal("agentgateway_domain"),
            "llm_proxy_port": "8093",
            "config_yaml": config_yaml(),
            "gitconfig": (files / "gitconfig").read_text(),
            "ov_auth_proxy_script": (files / "ov_auth_proxy.py").read_text(),
            "github_token_refresher_script": (files / "github_token_refresher.py").read_text(),
            "git_push_branches": push_branches(),
            "git_push_proxy_script": (files / "git_push_proxy.py").read_text(),
            "triage_profile_yaml": filled_yaml("triage_profile.yaml", {}),
            "ship_profile_yaml": filled_yaml(
                "ship_profile.yaml",
                {"runtime_host": literal("hermes_runtime_host"), "runtime_ssh_port": "2223"},
            ),
            "github_ship": (files / "github_ship.py").read_text().strip(),
            "github_triage": (files / "github_triage.py").read_text().strip(),
            "github_triage_yaml": (files / "github_triage.yaml").read_text().strip(),
            "approval_no_fallback": (files / "approval_no_fallback.py").read_text().strip(),
            "approval_no_fallback_yaml": (files / "approval_no_fallback.yaml").read_text().strip(),
            "mac_tools_guard": (files / "mac_tools_guard.py").read_text().strip(),
            "mac_tools_guard_yaml": (files / "mac_tools_guard.yaml").read_text().strip(),
            "skills": {"research/demo": "# Demo\n\nIt | has a pipe.\n"},
        }
    return given


@functools.cache
def job(name: str) -> dict[str, Any]:
    return render(name, arguments(name))


def render(name: str, values: dict[str, Any]) -> dict[str, Any]:
    source = json.dumps(str(SERVICES / f"{name}.hcl"))
    with tempfile.TemporaryDirectory() as created:
        folder = Path(created)
        given, rendered = folder / "values.json", folder / "job.hcl"
        given.write_text(json.dumps(values))
        call = f"templatefile({source}, jsondecode(file({json.dumps(str(given))})))"
        rendered.write_text(_console(folder, "", call))
        out = subprocess.run(
            ["nomad", "job", "run", "-output", str(rendered)], capture_output=True, text=True
        )
    assert out.returncode == 0, out.stderr
    parsed: dict[str, Any] = json.loads(out.stdout)["Job"]
    return parsed


def groups(name: str) -> dict[str, dict[str, Any]]:
    return {group["Name"]: group for group in job(name)["TaskGroups"]}


def tasks(name: str = "hermes") -> dict[str, Task]:
    return {task["Name"]: task for group in groups(name).values() for task in group["Tasks"]}


def services(name: str) -> list[dict[str, Any]]:
    found = [s for group in groups(name).values() for s in group["Services"] or []]
    return found + [s for task in tasks(name).values() for s in task["Services"] or []]


def nomad_folders(root: Path) -> dict[str, str]:
    """Where raw_exec puts a task's files. `root` stands for one allocation."""
    return {
        "NOMAD_ALLOC_DIR": str(root / "alloc"),
        "NOMAD_TASK_DIR": str(root / "task" / "local"),
        "NOMAD_SECRETS_DIR": str(root / "task" / "secrets"),
    }


def expand(text: str, variables: dict[str, str]) -> str:
    return re.sub(r"\$\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), text)


def environment(task: Task, folders: dict[str, str]) -> dict[str, str]:
    return folders | {k: expand(v, folders) for k, v in (task["Env"] or {}).items()}


def template(task: Task, name: str, folders: dict[str, str] | None = None) -> str:
    """A template of a task as Nomad writes it, for templates that read no secret."""
    [found] = [t for t in task["Templates"] if t["DestPath"].endswith(name)]
    text: str = found["EmbeddedTmpl"]
    known = folders or {}
    return re.sub(r'\{\{ env ["`](\w+)["`] \}\}', lambda m: known[m.group(1)], text)


def write_templates(task: Task, folders: dict[str, str]) -> None:
    for item in task["Templates"]:
        target = Path(folders["NOMAD_TASK_DIR"]).parent / item["DestPath"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(template(task, item["DestPath"], folders))


def config(folders: dict[str, str] | None = None) -> dict[str, Any]:
    known = folders or nomad_folders(Path("/alloc-dir"))
    loaded: dict[str, Any] = yaml.safe_load(template(tasks()["config"], "local/config.yaml", known))
    return loaded


def test_hermes_cannot_operate_the_apps_on_the_screen() -> None:
    assert "computer_use" in config()["agent"]["disabled_toolsets"]


def test_telegram_shows_no_link_previews() -> None:
    assert config()["telegram"]["extra"]["disable_link_previews"] is True


def flags(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, word in enumerate(args) if word == flag]


# --- the hermes job


def test_both_jobs_are_in_the_macbook_pool() -> None:
    for name in ("hermes", "hermes-runtime"):
        assert job(name)["NodePool"] == "macbook"
        constraints = list(job(name)["Constraints"] or [])
        for group in groups(name).values():
            constraints += group["Constraints"] or []
        assert not [c for c in constraints if "hostname" in c["LTarget"]]


def test_every_service_is_in_nomads_own_catalog() -> None:
    for name in ("hermes", "hermes-runtime"):
        assert services(name)
        assert {s["Provider"] for s in services(name)} == {"nomad"}


def test_hermes_is_native_with_its_task_names_and_vault_roles() -> None:
    assert job("hermes")["ID"] == "hermes"
    assert {task["Driver"] for task in tasks().values()} == {"raw_exec"}
    roles = {name: task["Vault"]["Role"] for name, task in tasks().items() if task["Vault"]}
    assert roles == {
        "config": "hermes",
        "ov-auth-proxy": "hermes",
        "hermes": "hermes",
        "dashboard": "hermes",
        "llm-token-proxy": "agentgateway-hermes",
        "github-token-refresher": "hermes-github",
    }


def test_no_task_of_hermes_needs_root() -> None:
    for group in groups("hermes").values():
        assert not group["Volumes"]
    for task in tasks().values():
        assert not task["User"]
        assert not task["VolumeMounts"]
        for item in task["Templates"] or []:
            assert item["Uid"] is None and item["Gid"] is None, item["DestPath"]


def test_no_container_path_is_left() -> None:
    gone = r"(?<![\w.}])/(?:secrets|alloc|local|tmp/hermes|tmp/setup\.sh|opt/hermes)\b"
    for name, task in tasks().items():
        texts = [json.dumps(task["Config"]), json.dumps(task["Env"])]
        texts += [t["EmbeddedTmpl"] for t in task["Templates"] or []]
        for text in texts:
            assert not re.findall(gone, text), name


LOOP_PARTS = ("hermes", "skills", "agents")


def loop_plugin(folder: Path, parts: tuple[str, ...] = LOOP_PARTS) -> Path:
    """A stand-in for the loop plugin's files, which the role puts on the Mac."""
    for part in parts:
        (folder / part).mkdir(parents=True)
    if "hermes" in parts:
        (folder / "hermes" / "plugin.yaml").write_text("name: loop-harness\n")
    return folder


def kmctl_plugin(install: Path) -> Path:
    """A stand-in for kmctl's plugin, which the role fetches with Hermes's other sources."""
    folder = install / "kmctl" / "packages" / "kmctl" / "apm"
    folder.mkdir(parents=True)
    (folder / "plugin.yaml").write_text("name: kmctl\n")
    return folder


def config_step(
    tmp_path: Path, curl: str = "#!/bin/sh\nexit 22\n", swap: tuple[str, str] = ("", "")
) -> tuple[Path, str]:
    """The data folder after the job's first task ran, and what the task printed."""
    folders, data, stubs = nomad_folders(tmp_path), tmp_path / "data", tmp_path / "stubs"
    data.mkdir(exist_ok=True)
    stubs.mkdir()
    (stubs / "curl").write_text(curl)
    (stubs / "curl").chmod(0o755)
    task = tasks()["config"]
    write_templates(task, folders)
    script = Path(expand(task["Config"]["args"][0], folders))
    loop = tmp_path / "loop"
    if not loop.exists():
        loop_plugin(loop)
    install = tmp_path / "install"
    if not install.exists():
        kmctl_plugin(install)
    text = script.read_text().replace("/opt/data", str(data)).replace(*swap)
    text = text.replace(f'"{literal("hermes_install")}/kmctl', f'"{install}/kmctl')
    script.write_text(text.replace(literal("hermes_loop_plugin"), str(loop)))

    ran = subprocess.run(
        ["sh", str(script)],
        env=folders | {"PATH": f"{stubs}:{os.environ['PATH']}"},
        cwd="/",
        check=True,
        capture_output=True,
        text=True,
    )
    return data, ran.stdout


def run_config_step(tmp_path: Path) -> Path:
    return config_step(tmp_path)[0]


def test_the_config_step_fills_the_data_folder(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    for name in (".env", "config.yaml", "SOUL.md"):
        assert (data / name).is_file(), name
    assert (data / ".env").stat().st_mode & 0o777 == 0o600
    skill = data / "skills-library" / "research" / "demo" / "SKILL.md"
    assert skill.read_text() == "# Demo\n\nIt | has a pipe.\n"
    for plugin in ("model-providers/agentgateway", "ask_diagnostician", "ask_maintainer"):
        assert (data / "plugins" / plugin / "__init__.py").is_file(), plugin


def test_the_mac_guard_is_installed_and_enabled(tmp_path: Path) -> None:
    """Hermes loads no plugin that `plugins.enabled` leaves out, and says nothing about it."""
    data = run_config_step(tmp_path)
    installed = data / "plugins" / "mac_tools_guard"
    source = (SERVICES / "hermes" / "mac_tools_guard.py").read_text()
    assert (installed / "__init__.py").read_text().strip() == source.strip()
    assert yaml.safe_load((installed / "plugin.yaml").read_text())["name"] == "mac_tools_guard"
    plugins = yaml.safe_load((data / "config.yaml").read_text())["plugins"]
    assert {"mac_tools_guard", "ask_diagnostician", "ask_maintainer"} <= set(plugins["enabled"])
    assert "mac_tools_guard" not in plugins["disabled"]


def servers_of(platform: str) -> set[str]:
    """Hermes 1.1.2: a list that names no MCP server gets every enabled one."""
    enabled = {name for name, entry in config()["mcp_servers"].items() if entry["enabled"]}
    listed = {name.removeprefix("mcp-") for name in config()["platform_toolsets"][platform]}
    return enabled & listed or enabled


def test_email_and_a2a_do_not_see_the_mac_server() -> None:
    assert servers_of("telegram") == {"github", "kmctl", "loopctl", "mac"}
    before = {"terminal", "web", "memory", "skills", "file", "cronjob"}
    for platform in ("email", "a2a"):
        assert servers_of(platform) == {"github"}
        assert before <= set(config()["platform_toolsets"][platform])
    chat = {"session_search", "delegation", "todo", "vision", "tts"}
    assert before | chat <= set(config()["platform_toolsets"]["telegram"])


def build_step() -> Task:
    [step] = [t for t in role_tasks() if t["name"] == "Build and sign MacTools"]
    return step


def test_hermes_starts_the_mac_server_through_the_app() -> None:
    entry = config()["mcp_servers"]["mac"]
    dest = role_variables()["macos_hermes_tools_dest"]
    assert entry["enabled"] is True
    assert entry["command"] == f"{dest}/MacTools.app/Contents/MacOS/MacTools"
    assert entry["args"] == ["serve"]
    # Whatever this app starts may read everything, so it takes no program from its caller.
    source = (MAC_TOOLS / "main.swift").read_text()
    serve = source.split("func serve(")[1].split("\n}\n")[0]
    assert source.count('case "serve": replaceSelf(with: [arguments[0], "serve-inner"])') == 1
    assert source.count('case "serve-inner": serve()') == 1
    assert "arguments[" not in serve and "CommandLine" not in serve
    assert "let (python, script) = bundled()" in serve
    bundled = source.split("func bundled(")[1].split("\n}\n")[0]
    assert 'Bundle.main.path(forResource: "server", ofType: "py")' in bundled
    assert 'Bundle.main.object(forInfoDictionaryKey: "MacToolsPython")' in bundled
    assert '"HOME": String(cString: getpwuid(getuid()).pointee.pw_dir)' in serve
    assert "ProcessInfo" not in serve


STAND_INS = {
    "swiftc": 'echo "$@" >>"$LOG.sources"; echo swiftc >>"$LOG"; '
    'while [ "$1" != -o ]; do shift; done; echo program >"$2"',
    "security": 'if [ "$1" = list-keychains ] && [ $# = 3 ]; then echo \'    "/login"\'; fi',
    "codesign": 'if [ "$2" = --sign ]; then echo "codesign $3" >>"$LOG"; fi',
    "openssl": 'if [ "$1" = req ]; then echo certificate >>"$LOG"; fi; exec REAL "$@"',
}


def builder(tmp_path: Path) -> Callable[[], tuple[bool, list[str]]]:
    """The role's build step on stand-ins: whether it changed something, and the programs it ran."""
    step = build_step()
    assert step["become"] is False
    stubs, log, dest = tmp_path / "stubs", tmp_path / "log", tmp_path / "Applications"
    for folder in (stubs, dest):
        folder.mkdir()
    for name, body in STAND_INS.items():
        real = shutil.which(name) or ""
        (stubs / name).write_text(f"#!/bin/sh\n{body.replace('REAL', real)}\n")
        (stubs / name).chmod(0o755)
    shutil.copytree(MAC_TOOLS, tmp_path / "mac-tools")
    given = role_variables() | {
        "macos_hermes_root": str(tmp_path),
        "macos_hermes_tools_dest": str(dest),
    }
    command = [jinja2.Template(a).render(given) for a in step["ansible.builtin.command"]["argv"]]

    def build() -> tuple[bool, list[str]]:
        log.write_text("")
        path = f"{stubs}:{os.environ['PATH']}"
        env = {"PATH": path, "MAC_TOOLS_BUILD_PATH": path, "LOG": str(log)}
        out = subprocess.run(command, env=env, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        changed = jinja2.Environment().compile_expression(step["changed_when"])
        return bool(
            changed(macos_hermes_tools={"stdout": out.stdout})
        ), log.read_text().splitlines()

    return build


def test_an_update_of_the_app_keeps_its_certificate(tmp_path: Path) -> None:
    """macOS ties the permissions a person gave to the certificate."""
    build, dest = builder(tmp_path), tmp_path / "Applications"
    changed, [made, compiled, signed] = build()
    assert (changed, made, compiled) == (True, "certificate", "swiftc")
    assert re.fullmatch(r"codesign [0-9A-F]{40}", signed)
    assert (dest / "MacTools.app/Contents/MacOS/MacTools").read_text() == "program\n"
    assert (tmp_path / "mac-tools-key" / "key.pem").stat().st_mode & 0o077 == 0

    assert build() == (False, [])

    with (tmp_path / "mac-tools" / "main.swift").open("a") as source:
        source.write("// changed\n")
    assert build() == (True, ["swiftc", signed])


def test_a_change_to_the_window_builds_the_app_again(tmp_path: Path) -> None:
    build, sources = builder(tmp_path), tmp_path / "log.sources"
    changed, [_, _, signed] = build()
    given = {Path(word).name for word in sources.read_text().split() if word.endswith(".swift")}
    assert changed and given == {"main.swift", "window.swift"}
    assert build() == (False, [])
    with (tmp_path / "mac-tools" / "window.swift").open("a") as source:
        source.write("// changed\n")
    assert build() == (True, ["swiftc", signed])


def test_the_overview_marks_the_tool_that_asks_first(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(MAC_TOOLS / "server.py"), "overview"],
        env={"HOME": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    marks = {tool["name"]: tool["asks"] for tool in json.loads(done.stdout)["tools"]}
    assert set(map(type, marks.values())) == {bool}
    asked = {
        name.removeprefix("mcp__mac__")
        for name, rule in config()["approvals"]["tools"].items()
        if name.startswith("mcp__mac__") and rule == "ask"
    }
    assert {name for name, asks in marks.items() if asks} == asked == {"shortcuts_run"}


def test_the_ssh_key_setting_names_the_hermes_tasks_file(tmp_path: Path) -> None:
    [key] = [t for t in tasks()["hermes"]["Templates"] if t["DestPath"].endswith("runtime_key")]
    assert key["Perms"] == "0400"
    setting = config(nomad_folders(tmp_path))["terminal"]["ssh_key"]
    # Not expanded: in a chat turn Hermes reads this section as it is in the file.
    assert "$" not in setting
    assert os.path.normpath(setting) == str(tmp_path / "hermes" / key["DestPath"])


def refreshers_file(folders: dict[str, str], token: str) -> None:
    refresher = environment(tasks()["github-token-refresher"], folders)
    target = Path(refresher["GH_TOKEN_FILE"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(token + "\n")


def test_the_github_mcp_server_gets_the_refreshers_token(tmp_path: Path) -> None:
    folders, stubs = nomad_folders(tmp_path), tmp_path / "stubs"
    refreshers_file(folders, "ghs_fresh")
    stubs.mkdir()
    (stubs / "npx").write_text('#!/bin/sh\necho "$GITHUB_PERSONAL_ACCESS_TOKEN"\n')
    (stubs / "npx").chmod(0o755)
    entry = config()["mcp_servers"]["github"]
    known = environment(tasks()["hermes"], folders)

    seen = subprocess.run(
        [entry["command"], *(expand(arg, known) for arg in entry["args"])],
        env={"PATH": f"{stubs}:{os.environ['PATH']}", "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
    ).stdout
    assert seen == "ghs_fresh\n"


def test_git_gets_the_refreshers_token(tmp_path: Path) -> None:
    folders = nomad_folders(tmp_path)
    refreshers_file(folders, "ghs_fresh")
    for name in ("hermes", "dashboard"):
        task = tasks()[name]
        gitconfig = Path(folders["NOMAD_TASK_DIR"]) / "gitconfig"
        gitconfig.parent.mkdir(parents=True, exist_ok=True)
        gitconfig.write_text(template(task, "gitconfig", folders))
        variables = environment(task, folders)
        assert variables["GIT_CONFIG_SYSTEM"] == str(gitconfig)
        out = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(tmp_path),
                "GIT_CONFIG_SYSTEM": str(gitconfig),
            },
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        assert "username=x-access-token\n" in out
        assert "password=ghs_fresh\n" in out


def test_git_asks_no_helper_set_before_ours(tmp_path: Path) -> None:
    folders = nomad_folders(tmp_path)
    refreshers_file(folders, "ghs_fresh")
    ours, before = tmp_path / "ours", tmp_path / "before"
    ours.write_text(template(tasks()["hermes"], "gitconfig", folders))
    before.write_text(
        '[credential]\n\thelper = "!f() { echo username=other; echo password=stale; }; f"\n'
        f"[include]\n\tpath = {ours}\n"
    )
    out = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        env={
            "PATH": os.environ["PATH"],
            "HOME": str(tmp_path),
            "GIT_CONFIG_SYSTEM": str(before),
        },
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "password=ghs_fresh\n" in out


def test_hermes_works_in_utc() -> None:
    assert config()["timezone"] == "UTC"
    for name in ("hermes", "dashboard"):
        assert (tasks()[name]["Env"] or {}).get("HERMES_TIMEZONE", "UTC") == "UTC"
    assert "HERMES_TIMEZONE" not in template(tasks()["config"], "hermes.env")


def test_a_failed_hermes_task_is_retried() -> None:
    group = groups("hermes")["hermes"]
    assert group["RestartPolicy"]["Mode"] == "delay"
    assert group["RestartPolicy"]["Attempts"] == 10


def run_start_script(
    tmp_path: Path, python_body: str
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run start-hermes.sh with stand-ins for python, hermes and sleep."""
    folders, data, install = nomad_folders(tmp_path), tmp_path / "data", tmp_path / "install"
    log = tmp_path / "log"
    refreshers_file(folders, "ghs_fresh")
    (data / "skills-library" / "research" / "demo").mkdir(parents=True)
    (data / "skills-library" / "research" / "demo" / "SKILL.md").touch()
    bundled = data / "skills" / "research" / "demo"
    binaries = install / "src" / ".venv" / "bin"
    binaries.mkdir(parents=True)
    stubs = {
        "python": python_body,
        "hermes": f'[ -e {bundled} ] && echo unpruned >> {log}; echo "hermes $*" >> {log}',
        "sleep": f"echo sleep >> {log}",
    }
    for name, body in stubs.items():
        (binaries / name).write_text(f"#!/bin/sh\n{body}\n")
        (binaries / name).chmod(0o755)
    task = tasks()["hermes"]
    write_templates(task, folders)
    script = Path(expand(task["Config"]["args"][0], folders))
    moved = script.read_text().replace(literal("hermes_install"), str(install))
    script.write_text(moved.replace("/opt/data", str(data)))
    path = task["Env"]["PATH"].replace(literal("hermes_install"), str(install))
    env = folders | {
        "PATH": path,
        "DIAGNOSIS_WEBHOOK_SECRET": "x",
        "TRACES_WEBHOOK_SECRET": "x",
        "GITHUB_TRIAGE_WEBHOOK_SECRET": "x",
        "GITHUB_SHIP_WEBHOOK_SECRET": "x",
    }
    run = subprocess.run(["sh", str(script)], env=env, capture_output=True, text=True)
    return run, log.read_text()


def test_the_start_fails_loudly_when_the_gateway_port_stays_taken(tmp_path: Path) -> None:
    log = tmp_path / "log"
    body = f'echo "$1" >> {log}; [ "$1" != "-c" ]'
    run, _ = run_start_script(tmp_path, body)
    assert run.returncode != 0
    assert "8642" in run.stderr
    assert "started" not in run.stdout
    assert (log.read_text().splitlines().count("sleep")) == 45


def test_the_start_waits_for_the_gateway_port_to_be_freed(tmp_path: Path) -> None:
    log, count = tmp_path / "log", tmp_path / "count"
    body = f"""
if [ "$1" = "-c" ]; then
  n=$(cat {count} 2>/dev/null || echo 0)
  n=$((n + 1))
  echo $n > {count}
  [ $n -ge 3 ]
else
  echo "$1" >> {log}
fi
"""
    run, output = run_start_script(tmp_path, body)
    assert run.returncode == 0, run.stderr
    assert output.splitlines().count("sleep") == 2
    assert output.splitlines()[-1] == "hermes gateway run"


def test_the_gateway_port_check_uses_a_plain_bind_and_agrees_with_one() -> None:
    script = template(tasks()["hermes"], "local/start-hermes.sh")
    [found] = re.findall(r"python -c '\n(.*?)\n\s*'; do", script, re.S)
    check = textwrap.dedent(found)
    assert "SO_REUSEADDR" not in check
    with socket.socket() as listener:
        listener.bind(("0.0.0.0", 0))
        listener.listen()
        port = listener.getsockname()[1]
        probe = check.replace("8642", str(port))
        busy = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True)
    assert busy.returncode != 0
    free = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True)
    assert free.returncode == 0, free.stderr


def test_the_start_syncs_then_prunes_then_runs_the_gateway(tmp_path: Path) -> None:
    folders, data, install = nomad_folders(tmp_path), tmp_path / "data", tmp_path / "install"
    log = tmp_path / "log"
    refreshers_file(folders, "ghs_fresh")
    (data / "skills-library" / "research" / "demo").mkdir(parents=True)
    (data / "skills-library" / "research" / "demo" / "SKILL.md").touch()
    bundled = data / "skills" / "research" / "demo"
    binaries = install / "src" / ".venv" / "bin"
    binaries.mkdir(parents=True)
    stubs = {
        "python": f'echo "$1" >> {log}; case $1 in *skills_sync.py) mkdir -p {bundled};; esac',
        "hermes": f'[ -e {bundled} ] && echo unpruned >> {log}; echo "hermes $*" >> {log}',
    }
    for name, body in stubs.items():
        (binaries / name).write_text(f"#!/bin/sh\n{body}\n:\n")
        (binaries / name).chmod(0o755)
    task = tasks()["hermes"]
    write_templates(task, folders)
    script = Path(expand(task["Config"]["args"][0], folders))
    moved = script.read_text().replace(literal("hermes_install"), str(install))
    script.write_text(moved.replace("/opt/data", str(data)))
    path = task["Env"]["PATH"].replace(literal("hermes_install"), str(install))

    env = folders | {
        "PATH": path,
        "DIAGNOSIS_WEBHOOK_SECRET": "x",
        "TRACES_WEBHOOK_SECRET": "x",
        "GITHUB_TRIAGE_WEBHOOK_SECRET": "x",
        "GITHUB_SHIP_WEBHOOK_SECRET": "x",
    }
    subprocess.run(["sh", str(script)], env=env, check=True)

    lines = log.read_text().splitlines()
    assert "tools/skills_sync.py" in lines
    assert lines[-1] == "hermes gateway run"
    assert "unpruned" not in lines


def test_the_images_environment_is_kept() -> None:
    install = role_variables()["macos_hermes_dir"]
    assert literal("hermes_install") == install
    build = json.dumps(role_tasks())
    for name in ("hermes", "dashboard"):
        env = tasks()[name]["Env"]
        for key in ("HERMES_HOME", "HOME", "HERMES_WRITE_SAFE_ROOT"):
            assert env[key] == "/opt/data", key
        for key in ("HERMES_WEB_DIST", "HERMES_TUI_DIR"):
            folder = Path(env[key])
            assert str(folder.parent) == install
            assert f"--out ../{folder.name}" in build


def test_the_dashboard_is_its_own_task() -> None:
    [name] = [n for n, t in tasks().items() if "dashboard" in t["Config"].get("args", [])]
    assert name != "hermes"
    task = tasks()[name]
    assert task["Config"]["command"].endswith("/hermes")
    args = task["Config"]["args"]
    assert args[0] == "dashboard" and "--no-open" in args
    assert (flags(args, "--host"), flags(args, "--port")) == (["0.0.0.0"], ["9119"])
    env = task["Env"]
    assert env["HERMES_DASHBOARD_OIDC_ISSUER"] and env["HERMES_DASHBOARD_OIDC_CLIENT_ID"]
    assert env["HERMES_DASHBOARD_OIDC_SCOPES"] == "openid email"
    assert not [n for n, t in tasks().items() if "HERMES_DASHBOARD" in (t["Env"] or {})]


def test_voice_notes_use_whisper_cpp_with_the_base_model() -> None:
    stt = config()["stt"]
    provider = stt["providers"][stt["provider"]]
    assert provider["type"] == "command"
    words = shlex.split(provider["command"])
    assert words[-2:] == ["{input_path}", "{output_path}"]
    [script] = [w for w in words if w.endswith(".py")]
    [written] = [
        t["ansible.builtin.template"]
        for t in role_tasks()
        if "transcribe" in str(t.get("ansible.builtin.template"))
    ]
    variables = role_variables()
    assert jinja2.Template(written["dest"]).render(variables) == script

    source = role_template(written["src"])
    build = json.dumps(role_tasks())
    assert f'WHISPER = "{variables["macos_hermes_dir"]}/bin/whisper-cli"' in source
    assert "bin/whisper-cli bin/whisper-cli" in build
    assert f'MODEL = "{variables["macos_hermes_root"]}/downloads/ggml-base.bin"' in source
    assert "file': 'ggml-base.bin" in str(role_tasks())


# --- the proxies


class Upstream(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen: list[dict[str, str]] = []
    release = threading.Event()

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        type(self).seen.append({k.lower(): v for k, v in self.headers.items()})
        self.send_response(200)
        if self.path == "/cut":
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"half")
            self.close_connection = True
            return
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        for event in (b"data: one\n\n", b"data: two\n\n"):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(event), event))
            type(self).release.wait(10)
        self.wfile.write(b"0\r\n\r\n")


@pytest.fixture
def upstream() -> Iterator[str]:
    Upstream.seen, Upstream.release = [], threading.Event()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def proxy(tmp_path: Path, upstream: str) -> Iterator[tuple[int, Path]]:
    """The llm-token-proxy task's own script, in front of `upstream`."""
    script, token = tmp_path / "proxy.py", tmp_path / "token"
    script.write_text(template(tasks()["llm-token-proxy"], "ov_auth_proxy.py"))
    token.write_text("first\n")
    port = free_port()
    variables = {"OV_UPSTREAM": upstream, "OV_TOKEN_FILE": str(token), "OV_LISTEN_PORT": str(port)}
    process = subprocess.Popen(
        [sys.executable, "-I", str(script)], env=variables, stderr=subprocess.DEVNULL
    )
    wait_for_port(port)
    yield port, token
    process.terminate()
    process.wait()


def free_port() -> int:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port: int = free.getsockname()[1]
    return port


def wait_for_port(port: int) -> None:
    for _ in range(100):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)
    raise AssertionError(f"nothing listens on {port}")


def listens_on(name: str, tmp_path: Path) -> str:
    """The address a proxy task binds when its rendered script runs with its environment."""
    folders, task = nomad_folders(tmp_path), tasks()[name]
    write_templates(task, folders)
    script = expand(task["Config"]["args"][-1], folders)
    check = (
        "import runpy, socketserver, sys\n"
        "def bind(self): print(*self.server_address); sys.exit()\n"
        "socketserver.TCPServer.server_bind = bind\n"
        f"runpy.run_path({script!r}, run_name='__main__')\n"
    )
    own = ("OV_", "GIT_", "GH_")
    env = {k: v for k, v in environment(task, folders).items() if k.startswith(own)}
    run = subprocess.run([sys.executable, "-c", check], env=env, capture_output=True, text=True)
    return run.stdout.strip()


def test_both_token_proxies_listen_on_loopback(tmp_path: Path) -> None:
    bound = {name: listens_on(name, tmp_path) for name in ("ov-auth-proxy", "llm-token-proxy")}
    assert bound == {"ov-auth-proxy": "127.0.0.1 1934", "llm-token-proxy": "127.0.0.1 8093"}


def test_the_proxy_streams_an_answer(proxy: tuple[int, Path]) -> None:
    port, _ = proxy
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("POST", "/v1/chat/completions", b"{}")
    response = connection.getresponse()
    first = response.read1(100)
    assert first == b"data: one\n\n"
    Upstream.release.set()
    assert first + response.read() == b"data: one\n\ndata: two\n\n"


def test_the_proxy_closes_on_a_cut_answer(proxy: tuple[int, Path]) -> None:
    port, _ = proxy
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("POST", "/cut", b"{}")
    with pytest.raises(http.client.IncompleteRead) as cut:
        connection.getresponse().read()
    assert cut.value.partial == b"half"


def test_the_proxy_replaces_the_callers_credentials(proxy: tuple[int, Path]) -> None:
    port, token = proxy
    Upstream.release.set()
    mine = {"Authorization": "Bearer mine", "x-api-key": "mine", "x-goog-api-key": "mine"}
    for value in ("first", "second"):
        token.write_text(value + "\n")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        connection.request("POST", "/", b"{}", mine)
        connection.getresponse().read()
        assert Upstream.seen[-1]["authorization"] == f"Bearer {value}"
        assert "mine" not in str(Upstream.seen[-1])


def test_the_proxies_dial_the_edge_over_tls() -> None:
    upstreams = {n: (t["Env"] or {}).get("OV_UPSTREAM") for n, t in tasks().items()}
    assert upstreams["ov-auth-proxy"] == "https://openviking-api.lab.orangecluster.nl"
    assert upstreams["llm-token-proxy"] == "https://agentgateway.lab.orangecluster.nl"
    script = (SERVICES / "hermes" / "ov_auth_proxy.py").read_text()
    assert not re.search(r"_create_unverified|CERT_NONE|check_hostname|ssl\.", script)


# --- the tunnel


def tunnel() -> tuple[str, list[str]]:
    """The group that runs the tunnel, and the arguments of its ssh."""
    [(group, args)] = [
        (group["Name"], task["Config"]["args"])
        for group in groups("hermes").values()
        for task in group["Tasks"]
        if task["Config"].get("command", "").endswith("/ssh")
    ]
    return group, args


def ssh_options() -> dict[str, str]:
    return dict(option.split("=", 1) for option in flags(tunnel()[1], "-o"))


def test_a2a_and_the_webhook_go_through_the_tunnel() -> None:
    assert tasks()["hermes"]["Env"]["A2A_HOST"] == "127.0.0.1"
    assert tasks()["hermes"]["Env"]["A2A_PORT"] == "9900"
    webhook = config()["gateway"]["platforms"]["webhook"]["extra"]
    assert (webhook["host"], webhook["port"]) == ("127.0.0.1", 8644)
    _, args = tunnel()
    assert args[-1].endswith("@192.168.2.50")
    assert flags(args, "-R") == [f"127.0.0.1:{p}:127.0.0.1:{p}" for p in TUNNEL_PORTS]


def test_the_tunnels_key_is_restricted() -> None:
    role = BOOTSTRAP / "roles" / "hermes_tunnel"
    defaults = yaml.safe_load((role / "defaults" / "main.yml").read_text())
    [task] = [t for t in role_tasks(role) if "permitlisten" in str(t)]
    line = jinja2.Template(task["ansible.builtin.copy"]["content"]).render(
        defaults | {"hermes_tunnel_public_key": "ssh-ed25519 AAAA hermes-tunnel"}
    )
    options, key = line.split(" ", 1)
    assert key.strip() == "ssh-ed25519 AAAA hermes-tunnel"
    assert options.split(",") == [
        "restrict",
        "port-forwarding",
        *(f'permitlisten="127.0.0.1:{port}"' for port in TUNNEL_PORTS),
        'permitopen="127.0.0.1:1"',
        'command="/bin/false"',
    ]


def test_the_tunnel_recovers_from_a_cut_connection() -> None:
    options = ssh_options()
    assert options["ExitOnForwardFailure"] == "yes"
    assert int(options["ServerAliveInterval"]) * int(options["ServerAliveCountMax"]) <= 300
    role = BOOTSTRAP / "roles" / "hermes_tunnel"
    [task] = [t for t in role_tasks(role) if "ClientAliveInterval" in str(t)]
    block = task["ansible.builtin.blockinfile"]["block"]
    interval, count = (
        int(re.search(rf"^\s*{key} (\d+)$", block, re.M).group(1))  # type: ignore[union-attr]
        for key in ("ClientAliveInterval", "ClientAliveCountMax")
    )
    assert 0 < interval * count <= 300


def test_a_failing_tunnel_does_not_stop_hermes() -> None:
    group, _ = tunnel()
    assert group not in {g["Name"] for g in groups("hermes").values() if "hermes" in str(g["Name"])}
    assert groups("hermes")[group]["RestartPolicy"]["Mode"] == "delay"


def test_the_tunnel_checks_radxas_host_key() -> None:
    options = ssh_options()
    assert options["StrictHostKeyChecking"] == "yes"
    known = options["UserKnownHostsFile"]
    [task] = [t for t in role_tasks() if "tunnel_known_hosts" in str(t)]
    variables = role_variables()
    assert jinja2.Template(task["ansible.builtin.copy"]["dest"]).render(variables) == known
    line = jinja2.Template(task["ansible.builtin.copy"]["content"]).render(variables)
    assert line.startswith("192.168.2.50 ssh-ed25519 ")


# --- the Mac


def verdict(rules: list[str], source: str, port: int, interface: str = "en0") -> str:
    """What pf does with a new TCP connection. Every rule here is `quick`, so the first wins."""
    for rule in rules:
        assert " quick" in rule, rule
        if on := re.search(r" on (\w+)", rule):
            if on.group(1) != interface:
                continue
        if " inet " in rule and ":" in source:
            continue
        if (sender := re.search(r" from (\S+)", rule)) and sender.group(1) not in ("any", source):
            continue
        if ports := re.search(r" port \{([^}]*)\}| port (\d+)", rule):
            if port not in {int(p) for p in re.findall(r"\d+", ports.group(0))}:
                continue
        return "pass" if rule.startswith("pass") else "block"
    return "pass"


def test_hermes_is_told_how_to_fill_in_a_web_form() -> None:
    needed = ("/opt/browser/bin/python", "/usr/bin/chromium", "--no-sandbox", "Playwright")
    [line] = [
        line
        for line in (SERVICES / "hermes" / "SOUL.md").read_text().splitlines()
        if all(word in line for word in needed)
    ]
    assert all(word in line.lower() for word in ("click", "fill", "form"))


def test_pf_admits_only_haproxys_node() -> None:
    lines = role_template("hermes.pf.j2").splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    for port in (8642, 9119):
        assert verdict(rules, "192.168.2.30", port) == "pass"
        assert verdict(rules, "127.0.0.1", port, "lo0") == "pass"
        for stranger in ("192.168.2.50", "203.0.113.9", "2001:db8::9"):
            assert verdict(rules, stranger, port) == "block"
    assert verdict(rules, "203.0.113.9", 22) == "pass"


def test_pf_admits_only_prometheus_to_node_exporter() -> None:
    lines = role_template("hermes.pf.j2").splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    assert verdict(rules, "192.168.2.47", 9100) == "pass"
    for stranger in ("192.168.2.30", "203.0.113.9", "2001:db8::9"):
        assert verdict(rules, stranger, 9100) == "block"
    for port in (8642, 9119):
        assert verdict(rules, "192.168.2.47", port) == "block"


def test_the_pf_rules_load_at_boot() -> None:
    written = [
        t["ansible.builtin.template"] for t in role_tasks() if "ansible.builtin.template" in t
    ]
    [daemon] = [t for t in written if t["dest"].startswith("/Library/LaunchDaemons/")]
    [rules] = [t["dest"] for t in written if t["src"] == "hermes.pf.j2"]
    plist = plistlib.loads(role_template(daemon["src"]).encode())
    assert plist["RunAtLoad"] is True
    command = " ".join(plist["ProgramArguments"])
    assert re.search(rf"pfctl -a com\.apple/\S+ -f {re.escape(rules)}", command)
    assert "pfctl -E" in command
    assert "/etc/pf.conf" not in json.dumps(role_tasks())


def test_every_download_is_pinned() -> None:
    defaults = role_variables()
    downloads = [t for t in role_tasks() if "ansible.builtin.get_url" in t]
    assert downloads
    for task in downloads:
        assert task["ansible.builtin.get_url"]["checksum"] == "sha256:{{ item.sha256 }}"
        for item in task["loop"]:
            digest = jinja2.Template(item["sha256"]).render(defaults)
            assert re.fullmatch(r"[0-9a-f]{64}", digest), item["file"]
    for source in defaults["macos_hermes_sources"]:
        assert re.fullmatch(r"[0-9a-f]{40}", source["commit"]), source["name"]

    shell = json.dumps(role_tasks())
    assert "curl" not in shell
    assert "fetch -q --depth 1 {{ item.url }} {{ item.commit }}" in shell
    assert "uv sync --quiet --frozen --python {{ macos_hermes_python_version }}" in shell
    for install in re.findall(r"(?:uv pip install|npm install|uv tool run)[^\\]*", shell):
        assert re.search(r"(==|@)\{\{ macos_hermes_\w+_version \}\}", install), install
    for name, value in defaults.items():
        if name.endswith("_version"):
            assert re.fullmatch(r"\d+\.\d+\.\d+", str(value)), name


def test_the_role_installs_the_same_hermes_and_plugins() -> None:
    defaults = role_variables()
    dockerfile = (REPO_ROOT / "applications" / "hermes" / "Dockerfile").read_text()
    assert defaults["macos_hermes_version"] == literal("hermes_version")
    commits = {s["name"]: s["commit"] for s in defaults["macos_hermes_sources"]}
    assert commits["openviking"] == OPENVIKING_COMMIT
    assert OPENVIKING_COMMIT in dockerfile
    shell = json.dumps(role_tasks())
    assert "openviking/examples/hermes-plugin src/plugins/memory/openviking" in shell
    [wrapper] = [t for t in role_tasks() if "openviking_tools" in str(t)]
    copy = wrapper["ansible.builtin.copy"]
    assert jinja2.Template(copy["dest"]).render(defaults).endswith("/src/plugins/memory/")
    assert Path(jinja2.Template(copy["src"]).render(defaults), "__init__.py").is_file()


def test_the_role_makes_the_data_folder() -> None:
    folders = [t["ansible.builtin.file"] for t in role_tasks() if "ansible.builtin.file" in t]
    paths = {jinja2.Template(f["path"]).render(role_variables() | {"item": ""}): f for f in folders}
    assert paths["/opt/data"]["state"] == "directory"
    assert paths["/opt/data"]["owner"] == "{{ ansible_user }}"


def test_spotlight_indexing_is_off() -> None:
    commands = [
        t["ansible.builtin.command"]["cmd"]
        for t in role_tasks(BOOTSTRAP / "roles" / "macos_node")
        if "ansible.builtin.command" in t
    ]
    assert "mdutil -a -i off" in commands


# --- the runtime


def test_the_runtime_keeps_its_limits_under_docker() -> None:
    assert {t["Driver"] for t in tasks("hermes-runtime").values()} == {"docker"}
    sshd = tasks("hermes-runtime")["sshd"]
    settings = sshd["Config"]
    assert settings.get("runtime", "runsc") == "runsc"
    assert settings["cap_drop"] == ["ALL"]
    assert sorted(settings["cap_add"]) == ["FOWNER", "SETGID", "SETUID", "SYS_CHROOT"]
    assert settings["security_opt"] == ["no-new-privileges"]
    assert settings["pids_limit"] == 4096
    vm = (BOOTSTRAP / "roles" / "macos_node" / "templates" / "sandbox.yaml.j2").read_text()
    [vm_gib] = re.findall(r"^memory: (\d+)GiB$", vm, re.M)
    all_three = [sshd, tasks("hermes-ship-runtime")["sshd"], tasks("hermes-forage")["forage"]]
    sizes = [task["Resources"] for task in all_three]
    caps = [size.get("MemoryMaxMB") or size["MemoryMB"] for size in sizes]
    # The rest is for the VM's kernel, Docker and gVisor itself.
    assert sum(caps) <= (int(vm_gib) - 2) * 1024
    assert not settings.get("privileged")
    assert settings.get("network_mode") != "host"


def test_the_sandbox_is_sized_for_builds() -> None:
    vm = (BOOTSTRAP / "roles" / "macos_node" / "templates" / "sandbox.yaml.j2").read_text()
    size = dict(re.findall(r"^(cpus|memory|disk): (\S+)$", vm, re.M))
    assert size == {"cpus": "12", "memory": "20GiB", "disk": "200GiB"}
    sshd = tasks("hermes-runtime")["sshd"]
    assert sshd["Resources"]["MemoryMB"] == 8192
    assert not sshd["Resources"].get("MemoryMaxMB")
    assert "cpu_hard_limit" not in sshd["Config"]


def test_the_runtimes_port_is_on_loopback() -> None:
    [group] = groups("hermes-runtime").values()
    [port] = group["Networks"][0]["ReservedPorts"]
    assert (port["Label"], port["Value"], port["HostNetwork"]) == ("ssh", 2222, "loopback")
    terminal = config()["terminal"]
    assert (terminal["ssh_host"], terminal["ssh_port"]) == ("127.0.0.1", 2222)


def test_the_runtime_gets_its_resolvers_from_docker() -> None:
    [group] = groups("hermes-runtime").values()
    assert [network["DNS"] for network in group["Networks"]] == [None]
    vm = (BOOTSTRAP / "roles" / "macos_node" / "templates" / "sandbox.yaml.j2").read_text()
    assert '"dns": ["1.1.1.1", "9.9.9.9"]' in vm


def test_the_runtimes_data_is_a_docker_volume() -> None:
    [group] = groups("hermes-runtime").values()
    assert not group["Volumes"]
    [sshd] = tasks("hermes-runtime").values()
    assert "volumes" not in sshd["Config"]
    [mount] = sshd["Config"]["mount"]
    assert mount["type"] == "volume"
    assert mount["target"] == "/opt/data"
    assert "/" not in mount["source"]


def start(tmp_path: Path, job_name: str, environment: dict[str, str]) -> dict[str, Any]:
    """A run of start.sh in a folder, with the keys encoded as the job's template does."""
    root, stubs = tmp_path / "root", tmp_path / "stubs"
    stubs.mkdir()
    for folder in ("alloc", "local", "secrets", "etc", "opt/data"):
        (root / folder).mkdir(parents=True)
    key = tmp_path / "key"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
    for name in ("sshd", "socat"):
        env = tmp_path / f"{name}.env"
        # Two relays may write at once. The rename keeps each file whole.
        (stubs / name).write_text(
            f'#!/bin/sh\necho "{name} $*"\nenv > {env}.$$\nmv {env}.$$ {env}\n'
        )
    (stubs / "setpriv").write_text(
        '#!/bin/sh\nwhile case $1 in --*) true;; *) false;; esac; do shift; done\nexec "$@"\n'
    )
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    script = re.sub(
        r"(?<![\w.>])/(alloc|local|secrets|etc|opt/data)\b",
        rf"{root}/\1",
        (RUNTIME / "start.sh").read_text(),
    ).replace("/usr/sbin/sshd", "sshd")
    (tmp_path / "start.sh").write_text(script)

    names = re.findall(r"^(\w+)=", template(tasks(job_name)["sshd"], "keys.env"), re.M)
    encoded = [base64.b64encode(f.read_bytes()).decode() for f in (key, key.with_suffix(".pub"))]
    # The relays hold the output open, so this also waits for those in the background.
    run = subprocess.run(
        ["sh", str(tmp_path / "start.sh")],
        env=environment
        | {
            "PATH": f"{stubs}:{os.environ['PATH']}",
            "GIT_CONFIG_SYSTEM": str(tmp_path / "gitconfig"),
        }
        | dict(zip(names, encoded, strict=True)),
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return {
        "key": key,
        "etc": root / "etc" / "sandbox",
        "tmp": tmp_path,
        "encoded": encoded,
        "calls": [line.split() for line in run.stdout.splitlines()],
    }


@pytest.fixture
def started(tmp_path: Path) -> dict[str, Any]:
    push = tasks("hermes-runtime")["sshd"]["Env"]["GIT_PUSH_PROXY"]
    return start(tmp_path, "hermes-runtime", {"OV_PROXY": "192.0.2.1:1", "GIT_PUSH_PROXY": push})


def forage_relays(run: dict[str, Any]) -> list[list[str]]:
    return [
        call[1:]
        for call in run["calls"]
        if call[0] == "socat" and any(part.startswith("TCP-LISTEN:3672,") for part in call)
    ]


def test_start_writes_the_keys_from_the_environment(started: dict[str, Any]) -> None:
    host_key = started["etc"] / "host_key"
    assert host_key.read_bytes() == started["key"].read_bytes()
    public = started["key"].with_suffix(".pub").read_bytes()
    assert (started["etc"] / "authorized_keys").read_bytes() == public
    assert host_key.stat().st_mode & 0o777 == 0o600
    subprocess.run(["ssh-keygen", "-y", "-f", str(host_key)], check=True, capture_output=True)


def test_start_drops_the_keys_from_the_environment(started: dict[str, Any]) -> None:
    secret = started["key"].read_text().splitlines()[1]
    for name in ("sshd", "socat"):
        env = (started["tmp"] / f"{name}.env").read_text()
        assert "PATH=" in env
        assert secret not in env
        assert not [value for value in started["encoded"] if value in env]
        assert "_B64=" not in env


def test_the_sandbox_dials_the_macs_openviking_proxy() -> None:
    assert tasks("hermes-runtime")["sshd"]["Env"]["OV_PROXY"] == "192.168.5.2:1934"


def test_the_sandbox_dials_forage_on_the_mac() -> None:
    values = list(tasks("hermes-runtime")["sshd"]["Env"].values())
    assert values.count("192.168.5.2:3672") == 1


def test_start_relays_forage_into_the_sandbox(tmp_path: Path) -> None:
    run = start(tmp_path, "hermes-runtime", tasks("hermes-runtime")["sshd"]["Env"])
    [[listener, target]] = forage_relays(run)
    assert "bind=127.0.0.1" in listener.split(",")
    address, *options = target.split(",")
    assert address == "TCP:192.168.5.2:3672"
    [seconds] = [o.removeprefix("connect-timeout=") for o in options if "connect-timeout" in o]
    assert 0 < float(seconds) <= 10


def test_the_build_sandbox_gets_no_forage_relay(tmp_path: Path) -> None:
    relays = {}
    for name in ("hermes-runtime", "hermes-ship-runtime"):
        (tmp_path / name).mkdir()
        run = start(tmp_path / name, name, tasks(name)["sshd"]["Env"])
        assert "sshd" in [call[0] for call in run["calls"]]
        relays[name] = len(forage_relays(run))
    assert relays == {"hermes-runtime": 1, "hermes-ship-runtime": 0}


def test_the_sandbox_sends_only_pushes_to_the_proxy(
    started: dict[str, Any], tmp_path: Path
) -> None:
    assert tasks("hermes-runtime")["sshd"]["Env"]["GIT_PUSH_PROXY"] == "192.168.5.2:1936"
    repo = tmp_path / "repo"
    env = os.environ | {"GIT_CONFIG_SYSTEM": str(started["tmp"] / "gitconfig")}
    env |= {"GIT_CONFIG_GLOBAL": "/dev/null"}
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    url = "https://github.com/JasperHG90/localstack"
    subprocess.run(["git", "remote", "add", "origin", url], cwd=repo, check=True, env=env)
    used = [
        subprocess.check_output(
            ["git", "remote", "get-url", *flag, "origin"], cwd=repo, text=True, env=env
        ).strip()
        for flag in ([], ["--push"])
    ]
    assert used == [url, "http://192.168.5.2:1936/JasperHG90/localstack"]


def test_a_command_may_run_for_fifteen_minutes() -> None:
    settings = config()
    limit = settings["terminal"]["timeout"]
    assert limit == 900
    for name in ("hermes", "dashboard"):
        assert int(tasks()[name]["Env"]["TERMINAL_MAX_FOREGROUND_TIMEOUT"]) >= limit
    assert min(settings["timeouts"]["tools"].values()) > limit


def passed_on(folder: Path, *given: str) -> list[str]:
    """What the wrapper gives to the real ssh."""
    real = folder / "ssh"
    real.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    real.chmod(0o755)
    wrapper = folder / "wrapper"
    wrapper.write_text((ROLE / "files" / "ssh").read_text().replace("/usr/bin/ssh", str(real)))
    return subprocess.check_output(["sh", str(wrapper), *given], text=True).splitlines()


def test_an_idle_chat_does_not_end_another_chats_command(tmp_path: Path) -> None:
    """Hermes closes the ssh connection all chats share when one of them has been idle."""
    install = literal("hermes_install")
    for name in ("hermes", "dashboard"):
        assert tasks()[name]["Env"]["PATH"].split(":")[0] == f"{install}/bin"
    [step] = [t for t in role_tasks() if t.get("ansible.builtin.copy", {}).get("src") == "ssh"]
    assert step["ansible.builtin.copy"]["dest"] == "{{ macos_hermes_dir }}/bin/ssh"
    assert step["ansible.builtin.copy"]["mode"] == "0755"

    socket_option = ["-o", "ControlPath=/tmp/a b.sock"]
    stop = [*socket_option, "-O", "stop", "agent@host"]
    assert passed_on(tmp_path, *socket_option, "-O", "exit", "agent@host") == stop
    command = [*socket_option, "-p", "2222", "agent@host", "echo -O exit"]
    assert passed_on(tmp_path, *command) == command


def test_the_ssh_wrapper_understands_how_1_1_2_closes_a_connection(tmp_path: Path) -> None:
    socket_option = ["-o", "ControlPath=/tmp/a b.sock"]
    closed = passed_on(tmp_path, *socket_option, "-O", "exit", "--", "agent@host")
    assert closed == [*socket_option, "-O", "stop", "--", "agent@host"]
    command = [*socket_option, "-p", "2222", "--", "agent@host", "echo -O exit"]
    assert passed_on(tmp_path, *command) == command


def test_the_role_and_the_job_name_hermes_1_1_2() -> None:
    defaults = role_variables()
    assert defaults["macos_hermes_version"] == literal("hermes_version") == "1.1.2"
    commits = {s["name"]: s["commit"] for s in defaults["macos_hermes_sources"]}
    assert commits["src"] == "d8778557d325ba4ad5c7da02ec9717c7e7b72e66"


def test_node_and_pyav_are_the_ones_hermes_1_1_2_locks() -> None:
    """The checksum is that of the .tar.gz; Hermes's pm/lock.json has the one of the .tar.xz."""
    defaults = role_variables()
    assert defaults["macos_hermes_node_version"] == "26.15.1"
    checksum = "e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32"
    assert defaults["macos_hermes_node_sha256"] == checksum
    assert defaults["macos_hermes_av_version"] == "18.1.1"


def test_new_defaults_are_set_to_what_0_23_4_did() -> None:
    settings = config()
    assert settings["cron"]["proactive"] is False
    assert settings["display"]["prompt_suggestions"] is False
    assert settings["plugins"]["auto_apply"] is False
    assert settings["plugins"]["auto_update_check_hours"] == 0
    assert "hermes-mobile-app-connector" in settings["plugins"]["disabled"]
    assert settings["security"]["allow_lazy_installs"] is False
    assert settings["compression"]["prepare_ahead"] is False
    assert settings["delegation"]["max_iterations"] == 250
    assert settings["goals"]["max_turns"] == 20


def test_the_dashboard_keeps_its_own_sessions() -> None:
    dashboard = config()["dashboard"]
    assert dashboard["sessions"] == "legacy"
    assert dashboard["public_url"] and dashboard["trusted_proxies"]


def test_images_use_the_gateway_and_voice_uses_macos() -> None:
    settings = config()
    assert settings["auxiliary"]["vision"] == {
        "provider": "agentgateway",
        "model": "gemini/gemini-flash-lite-latest",
    }
    speech = settings["tts"]
    provider = speech["providers"][speech["provider"]]
    assert provider["type"] == "command"
    assert shlex.split(provider["command"])[0] == "/usr/bin/say"
    assert "{input_path}" in provider["command"] and "{output_path}" in provider["command"]


def test_the_push_proxy_listens_on_loopback(tmp_path: Path) -> None:
    task = tasks()["git-push-proxy"]
    assert task["Driver"] == "raw_exec"
    assert task["Lifecycle"] == {"Hook": "prestart", "Sidecar": True}
    assert not task["Vault"]
    assert task["Env"]["GIT_OWNER"] == "JasperHG90"
    refresher = tasks()["github-token-refresher"]
    assert task["Env"]["GH_TOKEN_FILE"] == refresher["Env"]["GH_TOKEN_FILE"]
    assert listens_on("git-push-proxy", tmp_path) == "127.0.0.1 1936"


def test_terraform_refuses_a_bad_push_branch_list(tmp_path: Path) -> None:
    def plan(block: str) -> subprocess.CompletedProcess[str]:
        (tmp_path / "main.tf").write_text(block)
        command = ["terraform", "plan", "-input=false", "-no-color"]
        return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)

    unchanged = plan(push_branches_variable())
    assert unchanged.returncode == 0, unchanged.stderr
    bad: list[list[str]] = [[], [""], ["/"], ["a b"], ["a..b"], ["hermes/*"], ["hermes//"]]
    for branches in [*bad, ["hermes/", "a b"]]:
        refused = plan(push_branches_variable(branches))
        assert refused.returncode != 0, branches
        assert "Invalid value for variable" in refused.stderr, branches


# --- who finds Hermes


def mac_address() -> str:
    text = str(list(inventory("macbook.ini")["macbook"]))
    found = re.search(r"ansible_host=([\d.]+)", text)
    assert found
    return found.group(1)


def test_the_edge_dials_the_mac_for_the_dashboard() -> None:
    haproxy = (INFRA / "services" / "haproxy.hcl").read_text()
    backend = haproxy[haproxy.index("\nbackend hermesgw\n") :].split("\nbackend ", 2)[1]
    assert re.findall(r"^\s+server \S+ (\S+)", backend, re.M) == [f"{mac_address()}:9119"]


def test_the_tile_and_the_route_table_name_the_mac() -> None:
    text = (SERVICES / "dash" / "tiles.json").read_text()

    def tiles(node: Any) -> Iterator[dict[str, Any]]:
        if isinstance(node, dict):
            if node.get("key") == "hermes":
                yield node
            node = list(node.values())
        if isinstance(node, list):
            for child in node:
                yield from tiles(child)

    [tile] = tiles(json.loads(text))
    assert "radxa" not in json.dumps(tile)
    assert [j["node"] for j in tile["jobs"]] == ["hermes-macbook"]
    routes = (REPO_ROOT / "docs" / "reference" / "edge-routes.md").read_text()
    [row] = [line for line in routes.splitlines() if line.startswith("| `hermes-gateway.")]
    assert mac_address() in row and "9119" in row


def test_hermes_asks_before_it_runs_a_shortcut() -> None:
    approvals = config()["approvals"]
    assert approvals["tools"]["mcp__mac__shortcuts_run"] == "ask"
    source = (REPO_ROOT / "applications/mac-tools/server.py").read_text()
    listed = source.split("\nTOOLS = (")[1].split(")")[0]
    others = {f"mcp__mac__{name.strip()}" for name in listed.split(",") if name.strip()}
    others.remove("mcp__mac__shortcuts_run")
    assert len(others) == 32
    assert not [n for n in others if any(fnmatch.fnmatch(n, key) for key in approvals["tools"])]


# --- a decision model judges risky commands (ADR 0092)

JUDGE = "ollama/clef:27b"
NO_FALLBACK = SERVICES / "hermes" / "approval_no_fallback.py"
# FailoverReason of Hermes 1.1.2, which drops an answer with any other reason.
REASONS = {"unknown", "billing", "timeout", "auth", "rate_limit", "overloaded", "server_error"}


def key_variable() -> str:
    name: str = config()["plugins"]["entries"]["jev-approvals"]["settings"]["key_env"]
    return name


def test_only_the_main_profile_judges_commands(tmp_path: Path) -> None:
    data = run_config_step(tmp_path)
    modes = {
        home: yaml.safe_load((data / home / "config.yaml").read_text())["approvals"]["mode"]
        for home in (".", "profiles/triage", "profiles/ship")
    }
    assert modes == {".": "smart", "profiles/triage": "off", "profiles/ship": "off"}


def test_nothing_sets_yolo_mode(tmp_path: Path) -> None:
    assert "HERMES_YOLO_MODE" not in json.dumps(job("hermes"))
    written = list(run_config_step(tmp_path).rglob(".env"))
    assert len(written) == 3
    assert not [path for path in written if "HERMES_YOLO_MODE" in path.read_text()]


def test_approvals_ask_the_labs_decision_model() -> None:
    """A key in this section makes Hermes skip the plugin."""
    assert config()["auxiliary"]["approval"] == {
        "provider": "typesafe-jev",
        "model": JUDGE,
        "base_url": f"https://{literal('agentgateway_domain')}/v1/systemone",
    }
    assert "jev-approvals" not in config()["plugins"]["disabled"]


def test_the_decision_plugins_settings_name_its_key() -> None:
    settings = config()["plugins"]["entries"]["jev-approvals"]["settings"]
    assert set(settings) == {"key_env"}
    assert settings["key_env"] and settings["key_env"] != "AGENTGATEWAY_API_KEY"


def approvals_key_copy() -> tuple[str, str]:
    """The Terraform resource that holds Hermes's copy of the key: its name and its text."""
    text = (APPS / "secrets.tf").read_text()
    names = re.findall(r'^resource "vault_kv_secret_v2" "(\w+)" \{$', text, re.M)
    blocks = {n: _block(text, f'resource "vault_kv_secret_v2" "{n}" {{') for n in names}
    [found] = [item for item in blocks.items() if '["hermes-approvals"]' in item[1]]
    return found


def test_both_programs_get_the_approvals_key() -> None:
    name, block = approvals_key_copy()
    given = (APPS / "services.tf").read_text()
    [variable] = re.findall(rf"^\s*(\w+)\s+= vault_kv_secret_v2\.{name}\.path$", given, re.M)
    read = re.compile(
        rf'with secret "stand-in-{variable}" \}}\}}\n'
        rf"{key_variable()}=\{{\{{ \.Data\.data\.(\w+) \}}\}}\n"
    )
    for program in ("hermes", "dashboard"):
        found = [
            read.search(item["EmbeddedTmpl"])
            for item in tasks()[program]["Templates"]
            if item["Envvars"]
        ]
        [field] = [match[1] for match in found if match]
        assert re.search(rf"\b{field}\s*=", block), program


def test_the_approvals_key_may_use_one_model(tmp_path: Path) -> None:
    block = _block((APPS / "variables.tf").read_text(), 'variable "agentgateway_virtual_keys" {')
    keys = _console(tmp_path, block, "var.agentgateway_virtual_keys")
    assert keys["hermes-approvals"] == [JUDGE] == [config()["auxiliary"]["approval"]["model"]]


def test_hermes_may_read_a_copy_of_the_approvals_key() -> None:
    assert re.search(r'^\s*name\s+= "default/hermes/[\w-]+"$', approvals_key_copy()[1], re.M)


def test_the_no_fallback_plugin_is_installed(tmp_path: Path) -> None:
    installed = run_config_step(tmp_path) / "plugins" / "approval_no_fallback"
    assert (installed / "__init__.py").read_text().strip() == NO_FALLBACK.read_text().strip()
    about = yaml.safe_load((installed / "plugin.yaml").read_text())
    assert about["name"] == "approval_no_fallback"
    assert about.get("kind", "standalone") == "standalone"
    given = (APPS / "services.tf").read_text()
    for name in ("approval_no_fallback.py", "approval_no_fallback.yaml"):
        assert f'file("${{path.module}}/services/hermes/{name}")' in given


def test_the_no_fallback_plugin_is_on() -> None:
    plugins = config()["plugins"]
    assert "approval_no_fallback" in plugins["enabled"]
    assert "approval_no_fallback" not in plugins["disabled"]


def classified(provider: str, status: int | None) -> Any:
    """What the plugin's one hook answers to a failed call, with the arguments of Hermes 1.1.2."""
    found: dict[str, Any] = {}
    exec(compile(NO_FALLBACK.read_text(), str(NO_FALLBACK), "exec"), found)
    hooks: list[tuple[str, Callable[..., Any]]] = []
    found["register"](types.SimpleNamespace(register_hook=lambda *hook: hooks.append(hook)))
    [(name, hook)] = hooks
    assert name == "transform_api_error_classification"
    return hook(
        provider=provider,
        model=JUDGE,
        status_code=status,
        error_type="APIError",
        error_code=None,
        error_message="no",
        error_body={},
        error=RuntimeError("no"),
        approx_tokens=1,
        context_length=1,
        num_messages=1,
    )


@pytest.mark.parametrize(
    "status", [None, 200, 400, 401, 402, 403, 404, 429, 500, 502, 503, 504], ids=str
)
def test_no_failure_of_the_decision_model_falls_back(status: int | None) -> None:
    answer = classified("typesafe-jev", status)
    assert answer["should_fallback"] is False
    assert answer["reason"] in REASONS


@pytest.mark.parametrize("status", [None, 429, 503], ids=str)
def test_a_failed_decision_call_is_not_repeated(status: int | None) -> None:
    assert classified("typesafe-jev", status)["retryable"] is False


@pytest.mark.parametrize("status", [None, 402, 503], ids=str)
@pytest.mark.parametrize("provider", ["agentgateway", "custom", "openrouter", ""])
def test_other_providers_keep_their_fallback(provider: str, status: int | None) -> None:
    assert classified(provider, status) is None


def test_scheduled_jobs_run_marked_commands() -> None:
    assert config()["approvals"]["cron_mode"] == "approve"


def test_unattended_turns_run_marked_commands() -> None:
    assert config()["approvals"]["unattended_mode"] == "approve"


def test_the_gateway_page_lists_the_approvals_key() -> None:
    page = (REPO_ROOT / "docs" / "reference" / "llm-gateway.md").read_text()
    table = page.split("\n## Callers\n")[1].split("\n## ")[0]
    [row] = [line for line in table.splitlines() if "`hermes-approvals`" in line]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert "virtual key" in cells[1]
    assert cells[-1] == f"`{JUDGE}`"


# --- the trial of heartbeat2, with which Hermes comes back to a chat by itself


def heartbeat() -> dict[str, Any]:
    entry: dict[str, Any] = config()["plugins"]["entries"]["heartbeat2"]
    return entry


def test_heartbeat2_is_on() -> None:
    plugins = config()["plugins"]
    assert "heartbeat2" in plugins["enabled"]
    assert "heartbeat2" not in plugins["disabled"]


def test_heartbeat2_may_start_a_turn() -> None:
    assert heartbeat()["allow_gateway_injection"] is True
    assert "allow_gateway_injection" not in heartbeat()["settings"]


def test_hermes_asks_before_it_sets_a_wake() -> None:
    assert heartbeat()["settings"]["agent_can_create"] == "ask_first"


def test_heartbeat2_has_the_trials_daily_limits() -> None:
    limits = {
        "max_model_wakes_per_day": 4,
        "max_messages_per_day": 3,
        "role_turns_per_day_max": 1,
        "own_time_hours": 0,
    }
    found = {name: heartbeat()["settings"].get(name) for name in limits}
    assert found == limits
    assert {type(value) for value in found.values()} == {int}


def test_heartbeat2_is_quiet_in_the_dutch_night() -> None:
    settings = heartbeat()["settings"]
    assert settings["timezone"] == "Europe/Amsterdam"
    assert settings.get("quiet_hours", "22:00-08:00") == "22:00-08:00"
    assert settings.get("quiet_hours_urgent", False) is False


def test_heartbeat2_has_no_watchers() -> None:
    settings = heartbeat()["settings"]
    for source in ("command", "file", "process", "url", "events", "silence"):
        assert settings[f"source_{source}"] is False
    assert settings["probe_commands"] == ""


def test_mail_turns_do_not_get_heartbeat2s_tool() -> None:
    """Hermes 1.1.2 gives a plugin's tools to each platform that does not know them yet."""
    known, listed = config()["known_plugin_toolsets"], config()["platform_toolsets"]
    assert "heartbeat2" in known["email"]
    assert "heartbeat2" not in listed["email"]
    assert "heartbeat2" not in known.get("telegram", []) or "heartbeat2" in listed["telegram"]
    assert "heartbeat2" not in config()["agent"]["disabled_toolsets"]
