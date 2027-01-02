"""Hermes's shell, files and Python run in the hermes-runtime job, apart from its tokens.

Each test pins one part of that split that could be undone by an edit that
looks harmless (spike: .okf/prototypes/hermes-shell-in-a-gvisor-sandbox-over-ssh).
"""

import functools
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
SERVICES = REPO_ROOT / "deployments" / "applications" / "services"
RUNTIME_JOB = (SERVICES / "hermes-runtime.hcl").read_text()
IMAGE = REPO_ROOT / "applications" / "hermes-runtime"
ROLE = REPO_ROOT / "bootstrap" / "roles" / "gvisor_runtime" / "files"


def config() -> dict[str, Any]:
    text = (SERVICES / "hermes" / "config.yaml").read_text()
    parsed = yaml.safe_load(text.replace("${runtime_ssh_port}", "2222"))
    assert isinstance(parsed, dict)
    return parsed


def test_the_shell_runs_over_ssh_and_gets_no_credentials() -> None:
    terminal = config()["terminal"]

    assert terminal["backend"] == "ssh"
    assert "env_passthrough" not in terminal
    assert "code_execution" not in config()
    assert "AcceptEnv" not in re.sub(r"#.*", "", (IMAGE / "sshd_config").read_text())


def test_the_runtime_cannot_edit_hermes_skills() -> None:
    assert config()["terminal"]["sync_back_max_bytes"] == 0


def test_browser_exec_is_off_for_every_platform() -> None:
    # platform_toolsets cannot do this: a platform it leaves out, such as cron,
    # gets Hermes's defaults, and those hold `browser`.
    assert "browser" in config()["agent"]["disabled_toolsets"]


def test_no_skill_sends_the_model_to_browser_exec() -> None:
    skills = list((SERVICES / "hermes" / "skills").rglob("SKILL.md"))

    assert skills
    assert [str(s) for s in skills if "browser_exec" in s.read_text()] == []


def test_the_sandbox_holds_no_vault_token() -> None:
    vault = re.findall(r"vault \{(.*?)\}", RUNTIME_JOB, re.S)

    assert vault
    for block in vault:
        assert re.search(r"env\s+= false", block)
        assert re.search(r"disable_file\s+= true", block)


def test_start_closes_nomads_folders_before_sshd() -> None:
    start = (IMAGE / "start.sh").read_text()

    closes = re.search(r"^chmod 0700 /alloc /local /secrets$", start, re.M)
    assert closes
    # A path below one fails on the second start, and the job never comes back.
    assert re.findall(r"^chmod", start, re.M) == ["chmod"]
    assert "set -e" in start[: closes.start()]
    assert closes.start() < start.index("exec /usr/sbin/sshd")


def test_the_sandbox_service_needs_its_egress_rules() -> None:
    unit = (ROLE / "podman-gvisor.service").read_text()

    assert re.search(r"^Requires=.*\bsandbox-egress\.service\b", unit, re.M)
    assert re.search(r"^After=.*\bsandbox-egress\.service\b", unit, re.M)


def test_the_egress_rules_fence_the_lan_both_ways() -> None:
    rules = (ROLE / "sandbox-egress.nft").read_text()

    assert "192.168.0.0/16" in rules
    assert 'oifname "sbx0" ct state new drop' in rules
    accepts = re.findall(r'iifname "sbx0" (.*) accept', rules)
    assert sorted(set(accepts)) == [
        "ct state established,related",
        "ip daddr 192.168.2.50 tcp dport 1934",
    ]


def test_commits_have_the_app_as_author(tmp_path: Path) -> None:
    [settings] = re.findall(
        r'^if \[ -n "\$GIT_PUSH_PROXY" \]; then\n.*?^fi$',
        (IMAGE / "start.sh").read_text(),
        re.M | re.S,
    )
    environment = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "GIT_CONFIG_SYSTEM": str(tmp_path / "system"),
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_PUSH_PROXY": "127.0.0.1:1",
    }
    run = functools.partial(
        subprocess.run, cwd=tmp_path, env=environment, check=True, capture_output=True, text=True
    )
    run(["sh", "-ec", settings])
    run(["sh", "-ec", "git init -q . && git commit -q --allow-empty -m x"])
    names = run(["git", "log", "-1", "--format=%an%n%cn"]).stdout.splitlines()
    mails = run(["git", "log", "-1", "--format=%ae%n%ce"]).stdout.splitlines()
    assert names == ["localstack-hermes[bot]"] * 2
    # The number is the bot account's: gh api 'users/localstack-hermes[bot]' --jq .id
    assert mails == ["369121694+localstack-hermes[bot]@users.noreply.github.com"] * 2
    services = (SERVICES.parent / "services.tf").read_text()
    for job in ("hermes_runtime", "hermes_ship_runtime"):
        block = services.split(f'resource "nomad_job" "{job}"')[1]
        assert re.findall(r'version\s+= "([^"]+)"', block)[0] == "0.1.7"


def test_both_sandboxes_run_the_image_with_forages_relay() -> None:
    services = (SERVICES.parent / "services.tf").read_text()
    blocks = [
        services.split(f'resource "nomad_job" "{job}"')[1]
        for job in ("hermes_runtime", "hermes_ship_runtime")
    ]
    versions = [re.findall(r'version\s+= "([^"]+)"', block)[0] for block in blocks]
    assert versions == ["0.1.7", "0.1.7"]
    assert "FORAGE_PROXY" in (IMAGE / "start.sh").read_text()


def test_the_image_has_build_and_office_tools() -> None:
    services = (SERVICES.parent / "services.tf").read_text()
    runtime = services.split('resource "nomad_job" "hermes_runtime"')[1]
    assert re.findall(r'version\s+= "([^"]+)"', runtime)[0] == "0.1.7"
    dockerfile = (IMAGE / "Dockerfile").read_text()
    commands = re.sub(r"^\s*#.*$", "", dockerfile, flags=re.M)
    packages = set(commands.split())
    assert packages >= {
        "golang",
        "rustc",
        "cargo",
        "cmake",
        "default-jdk-headless",
        "sqlite3",
        "just",
        "shellcheck",
        "ffmpeg",
        "tmux",
        "libreoffice-writer-nogui",
        "libreoffice-calc-nogui",
        "libreoffice-impress-nogui",
        "python3-docx",
        "python3-openpyxl",
    }
    assert any(package.startswith("python-pptx==") for package in packages)
