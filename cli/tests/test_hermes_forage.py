"""forage, which reads web pages for Hermes: its job, its network and its plugin."""

import copy
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import urlsplit

import pytest
import yaml

from tests import test_macbook_node as node
from tests.test_agentgateway import APPS, REPO_ROOT
from tests.test_hermes_asks_diagnostician import Deploy, files
from tests.test_hermes_on_macbook import config, groups, job, run_config_step, tasks

JOB = "hermes-forage"
IMAGE = (
    "ghcr.io/aldemaroc/forage"
    "@sha256:fbfa3ef909a02d288ff71f0043075d315502c59b701a26895a2d9e56c7319aa5"
)
NODE_PAGE = REPO_ROOT / ".okf" / "nodes" / "macbook.md"


def task() -> dict[str, Any]:
    [only] = tasks(JOB).values()
    return only


def group() -> dict[str, Any]:
    [only] = groups(JOB).values()
    return only


def settings() -> dict[str, Any]:
    found: dict[str, Any] = task()["Config"]
    return found


def chain(name: str) -> list[str]:
    table = node.block(
        node.vm_file("/etc/nftables.d/sandbox-egress.nft"), "table inet sandbox_egress {"
    )
    found: list[str] = node.lines(node.block(table, f"chain {name} "))
    return found


def cap(name: str) -> int:
    [only] = tasks(name).values()
    size = only["Resources"]
    return int(size.get("MemoryMaxMB") or size["MemoryMB"])


# --- the job


def test_forage_is_a_job_of_its_own_from_the_pinned_image() -> None:
    services = (APPS / "services.tf").read_text()
    block = services.split('resource "nomad_job" "hermes_forage" {')[1].split("\n}\n")[0]
    assert "services/hermes-forage.hcl" in block
    assert job(JOB)["NodePool"] == "macbook"
    assert (task()["Driver"], settings()["image"]) == ("docker", IMAGE)


def test_forage_gets_no_secret() -> None:
    assert not task().get("Vault")
    identities = [task().get("Identity"), *(task().get("Identities") or [])]
    assert not [i for i in identities if i and (i.get("Env") or i.get("File"))]
    assert "secret" not in json.dumps(task().get("Templates") or [])
    words = ("TOKEN", "KEY", "SECRET", "PASSWORD")
    assert not [name for name in task()["Env"] or {} if any(word in name for word in words)]


def test_forage_has_no_capability() -> None:
    assert settings()["cap_drop"] == ["ALL"]
    assert not settings().get("cap_add")
    assert "no-new-privileges" in settings()["security_opt"]
    assert not settings().get("privileged")


def test_forage_runs_under_gvisor() -> None:
    [daemon] = re.findall(r"^echo '(\{.*\})' \\$", node.vm_script(), re.M)
    assert settings().get("runtime", json.loads(daemon)["default-runtime"]) == "runsc"


def test_forages_port_is_on_loopback() -> None:
    [network] = group()["Networks"]
    assert not network["DynamicPorts"]
    [port] = network["ReservedPorts"]
    assert (port["HostNetwork"], port["To"]) == ("loopback", 3672)
    assert port["Value"]
    assert settings()["ports"] == [port["Label"]]


def test_forage_may_use_4_gb() -> None:
    size = task()["Resources"]
    assert size["MemoryMB"] == 4096
    assert size.get("MemoryMaxMB") in (None, 0, 4096)


def test_the_runtime_keeps_8_gb() -> None:
    size = tasks("hermes-runtime")["sshd"]["Resources"]
    assert size["MemoryMB"] == 8192
    assert size.get("MemoryMaxMB") in (None, 0, 8192)


def test_the_three_containers_fit_in_the_vm() -> None:
    [vm_gib] = re.findall(r"^memory: (\d+)GiB$", node.template("sandbox.yaml.j2"), re.M)
    caps = [cap(name) for name in ("hermes-runtime", "hermes-ship-runtime", JOB)]
    assert sum(caps) <= (int(vm_gib) - 2) * 1024


# --- its network


def test_forage_is_alone_on_its_own_network() -> None:
    network = settings()["network_mode"]
    assert network not in ("host", "bridge", "default")
    for other in ("hermes-runtime", "hermes-ship-runtime"):
        [only] = tasks(other).values()
        assert only["Config"].get("network_mode") != network
    text = node.template("sandbox.yaml.j2")
    command = f"docker network create --opt com.docker.network.bridge.name=forage0 {network}\n"
    assert text.count("bridge.name=forage0") == text.count(command) == 1
    loaded = text.index("systemctl enable --now sandbox-egress.service")
    assert loaded < text.index(command)


def test_forage_reaches_nothing_private() -> None:
    forward = chain("forward")
    [jump] = [rule for rule in forward if "forage0" in rule]
    fence = jump.removeprefix('iifname "forage0" jump ')
    assert [rule for rule in forward if rule.endswith(f"jump {fence}")] == [jump]
    assert {'iifname "docker0" jump fence', 'iifname "ship0" jump ship_fence'} <= set(forward)
    known, private, six = chain(fence)
    assert known == "ct state established,related accept"
    assert private.startswith("ip daddr {") and private.endswith("} drop")
    assert set(re.findall(r"[\d.]+/\d+", private)) == node.PRIVATE
    assert six == "meta nfproto ipv6 drop"


def test_only_the_chat_sandbox_reaches_forage() -> None:
    jumps = [re.fullmatch(r'iifname "(\w+)" jump (\w+)', rule) for rule in chain("forward")[1:]]
    reaches = {
        jump[1]
        for jump in jumps
        if jump
        for rule in chain(jump[2])
        if rule.endswith("accept") and "3672" in re.findall(r"\d+", rule.partition("dport")[2])
    }
    assert all(jumps) and reaches == {"docker0"}


def test_forage_cannot_open_a_connection_to_the_vm() -> None:
    [rule] = chain("input")[1:]
    assert rule.endswith("ct state new drop")
    assert set(re.findall(r'"(\w+)"', rule)) == {"docker0", "ship0", "forage0"}


def test_the_vm_reaches_forages_port() -> None:
    rules = chain("output")
    [accept] = [rule for rule in rules if rule.startswith("oifname") and "forage0" in rule]
    assert accept.endswith("accept")
    assert set(re.findall(r'"(\w+)"', accept)) == {"lo", "docker0", "ship0", "forage0"}
    assert rules.index(accept) < rules.index("jump fence")


# --- what the container starts

MADE_UP: dict[str, Any] = {
    "server": {"host": "0.0.0.0", "port": 3672, "workers": 2, "max_inflight": 64},
    "cache": {
        "enabled": True,
        "max_entries": 500,
        "search": {"enabled": True, "ttl": 300},
        "extract": {"enabled": True, "ttl": 60},
    },
    "extract": {"domain_overrides": {"example.org": {"workers": 7}}},
    "browser": {"workers": 5, "max_pages": 5},
    "metrics": {"enabled": True},
}


def started(tmp_path: Path, made_up: dict[str, Any] = MADE_UP) -> tuple[str, dict[str, Any]]:
    """The name servers and the settings that forage has when its program starts."""
    config, resolv = tmp_path / "config.yaml", tmp_path / "resolv.conf"
    config.write_text(yaml.safe_dump(made_up, sort_keys=False))
    resolv.write_text("nameserver 127.0.0.11\n")
    python = tmp_path / "bin" / "python"
    python.parent.mkdir()
    python.write_text(
        f'#!/bin/sh\n[ "$*" = "-m app.main" ] || exit 9\n'
        f"cp '{resolv}' '{tmp_path}/seen.conf'\ncp \"$FORAGE_CONFIG\" '{tmp_path}/seen.yaml'\n"
    )
    python.chmod(0o755)
    moved = {"/etc/resolv.conf": str(resolv), "/etc/forage/config.yaml": str(config)}
    command = [settings()["command"], *settings()["args"]]
    for old, new in moved.items():
        command = [part.replace(old, new) for part in command]
    given: dict[str, str] = {"FORAGE_CONFIG": "/etc/forage/config.yaml", **(task()["Env"] or {})}
    environment = {name: moved.get(value, value) for name, value in given.items()}
    environment["PATH"] = f"{python.parent}:{os.environ['PATH']}"
    subprocess.run(command, env=environment, check=True, cwd=tmp_path)
    return (tmp_path / "seen.conf").read_text(), yaml.safe_load(
        (tmp_path / "seen.yaml").read_text()
    )


def test_forage_writes_its_name_server_first(tmp_path: Path) -> None:
    [network] = group()["Networks"]
    assert not network["DNS"]
    servers = re.findall(r"^nameserver (\S+)$", started(tmp_path)[0], re.M)
    assert servers
    assert not [s for s in servers if re.match(r"(10|127|169\.254|172|192\.168)\.", s)]


def test_forage_starts_with_one_worker_and_the_images_settings(tmp_path: Path) -> None:
    expected = copy.deepcopy(MADE_UP)
    expected["server"]["workers"] = 1
    expected["cache"]["enabled"] = False
    assert started(tmp_path)[1] == expected


def test_forage_starts_with_its_shared_cache_off(tmp_path: Path) -> None:
    seen = started(tmp_path)[1]
    assert seen["cache"] == MADE_UP["cache"] | {"enabled": False}
    assert seen["server"] == MADE_UP["server"] | {"workers": 1}
    rest = [name for name in MADE_UP if name not in ("cache", "server")]
    assert {name: seen[name] for name in rest} == {name: MADE_UP[name] for name in rest}


def test_forage_does_not_start_without_the_cache_line(tmp_path: Path) -> None:
    made_up = copy.deepcopy(MADE_UP)
    made_up["metrics"]["enabled"] = False
    without = copy.deepcopy(made_up)
    del without["cache"]["enabled"]
    (tmp_path / "with").mkdir()
    (tmp_path / "without").mkdir()
    assert started(tmp_path / "with", made_up)[1]["cache"]["enabled"] is False
    with pytest.raises(subprocess.CalledProcessError):
        started(tmp_path / "without", without)
    assert not (tmp_path / "without" / "seen.yaml").exists()


def test_forage_keeps_no_list_of_pages() -> None:
    assert task()["Env"]["FORAGE_REQLOG"] == "0"


def test_the_steps_load_the_rules_before_the_network() -> None:
    make = (
        "docker network create --opt com.docker.network.bridge.name=forage0 "
        + settings()["network_mode"]
    )
    parts = re.split(r"^(?=- |#)", NODE_PAGE.read_text(), flags=re.M)
    [steps] = [part for part in parts if make in part]
    load = "nft -f /etc/nftables.d/sandbox-egress.nft"
    assert load in steps and steps.index(load) < steps.index(make)
    assert "limactl delete" not in steps
    assert "restart sandbox-egress" not in steps


# --- the plugin that Hermes reads pages with

COMMIT = "52a543779b259bfc77f2a94cacd0128a7f0d12aa"
ARCHIVE = f"https://github.com/aldemaroc/forage/archive/{COMMIT}.tar.gz"
ARCHIVE_SHA256 = "e373194ad1a65ab1814c1e2667f86c474ebcd20b15f6f64ac4a5f07a04a5c83a"
AVAILABLE = "        return bool(_forage_url())\n"
PROVIDER = f"""import os

import httpx
from agent.web_search_provider import WebSearchProvider


def _forage_url() -> str:
    return os.getenv("FORAGE_URL", "http://localhost:3672")


class ForageWebSearchProvider(WebSearchProvider):
    @property
    def name(self) -> str:
        return "forage"

    def is_available(self) -> bool:
{AVAILABLE}
    def supports_extract(self) -> bool:
        return True

    def other(self) -> bool:
{AVAILABLE}"""
PROBLEMS = ("fails", "changed", "other code")


class ForageDeploy(Deploy):
    repository, sha256 = "aldemaroc/forage", ARCHIVE_SHA256

    def __init__(self, folder: Path) -> None:
        self.folder, self.plugins = folder, folder / "data" / "plugins"
        self.archive, self.asked = folder / "forage.tar.gz", folder / "asked"
        self.top = folder / "source" / f"forage-{COMMIT}"
        self.source = self.top / "plugins" / "web" / "forage"
        (self.source / "more").mkdir(parents=True)
        for name in ("__init__.py", "plugin.yaml", "more/a.py"):
            (self.source / name).write_text(f"# {name}, new\n")
        (self.source / "provider.py").write_text(PROVIDER)
        (self.top / "README.md").write_text("outside the plugin\n")
        self.pack()

    def pack(self) -> None:
        with tarfile.open(self.archive, "w:gz") as archive:
            archive.add(self.top, arcname=self.top.name)

    def earlier(self) -> dict[str, bytes]:
        (self.plugins / "web-forage").mkdir(parents=True)
        for name in ("provider.py", "gone.py"):
            (self.plugins / "web-forage" / name).write_text(f"# {name}, old\n")
        return self.installed()

    def installed(self) -> dict[str, bytes]:
        return files(self.plugins / "web-forage", ".")

    def run_into(self, problem: str) -> str:
        if problem != "other code":
            return self.run(fails=problem == "fails", changed=problem == "changed")
        other = PROVIDER.replace(AVAILABLE, "        return bool(_forage_url() and True)\n", 1)
        (self.source / "provider.py").write_text(other)
        self.pack()
        return self.run()

    def config(self) -> dict[str, Any]:
        found: dict[str, Any] = yaml.safe_load((self.plugins.parent / "config.yaml").read_text())
        return found


@pytest.fixture
def deploy(tmp_path: Path) -> ForageDeploy:
    return ForageDeploy(tmp_path)


def test_the_setup_script_copies_forages_plugin(deploy: ForageDeploy) -> None:
    deploy.earlier()
    deploy.run()
    expected = files(deploy.source, ".")
    changed = PROVIDER.replace(AVAILABLE, "        return False\n", 1)
    assert deploy.installed() == expected | {"provider.py": changed.encode()}


@pytest.mark.parametrize("url", [None, "http://127.0.0.1:3672"])
def test_the_installed_plugin_is_never_available_for_search(
    deploy: ForageDeploy, monkeypatch: pytest.MonkeyPatch, url: str | None
) -> None:
    deploy.run()
    base = ModuleType("agent.web_search_provider")
    base.WebSearchProvider = object  # type: ignore[attr-defined]
    stand_ins = {base.__name__: base, "agent": ModuleType("agent"), "httpx": ModuleType("httpx")}
    for name, module in stand_ins.items():
        monkeypatch.setitem(sys.modules, name, module)
    if url:
        monkeypatch.setenv("FORAGE_URL", url)
    else:
        monkeypatch.delenv("FORAGE_URL", raising=False)
    plugin: dict[str, Any] = {}
    exec(deploy.installed()["provider.py"], plugin)
    provider = plugin["ForageWebSearchProvider"]()
    assert provider.name == "forage"
    assert provider.is_available() is False
    assert provider.supports_extract() is True


def test_only_page_reading_goes_to_forage(deploy: ForageDeploy) -> None:
    deploy.run()
    web = deploy.config()["web"]
    assert web["extract_backend"] == "forage"
    assert not {"backend", "search_backend", "provider_tier"} & set(web)
    assert web.get("keyless_rescue", True) is True


def test_forages_plugin_comes_from_the_pinned_commit(deploy: ForageDeploy) -> None:
    deploy.run()
    assert re.findall(r"https://\S*aldemaroc/forage\S*", deploy.asked.read_text()) == [ARCHIVE]
    script = next(
        t["EmbeddedTmpl"]
        for t in tasks()["config"]["Templates"]
        if t["DestPath"].endswith("setup.sh")
    )
    assert re.findall(r"^FORAGE_SHA256=\"(\w+)\"$", script, re.M) == [ARCHIVE_SHA256]
    assert 'fetch forage aldemaroc/forage "$FORAGE_REF" "$FORAGE_SHA256"' in script


@pytest.mark.parametrize("earlier", [True, False])
@pytest.mark.parametrize("problem", PROBLEMS)
def test_the_setup_script_finishes_without_forages_plugin(
    deploy: ForageDeploy, problem: str, earlier: bool
) -> None:
    if earlier:
        deploy.earlier()
    said = deploy.run_into(problem)
    assert "hermes: config sync complete" in said
    assert re.search(r"WARN.*forage", said)


@pytest.mark.parametrize("problem", PROBLEMS)
def test_a_failed_update_keeps_the_last_plugin(deploy: ForageDeploy, problem: str) -> None:
    before = deploy.earlier()
    deploy.run_into(problem)
    assert ARCHIVE in deploy.asked.read_text()
    assert deploy.installed() == before
    assert deploy.config()["web"]["extract_backend"] == "forage"


@pytest.mark.parametrize("problem", PROBLEMS)
def test_a_failed_first_deploy_leaves_page_reading_as_it_was(
    deploy: ForageDeploy, problem: str
) -> None:
    deploy.run_into(problem)
    assert ARCHIVE in deploy.asked.read_text()
    assert not (deploy.plugins / "web-forage").exists()
    written = deploy.config()
    assert {"terminal", "plugins"} <= set(written)
    assert not {"extract_backend", "backend"} & set(written.get("web") or {})


def test_forages_plugin_is_on(deploy: ForageDeploy) -> None:
    deploy.run()
    plugins = deploy.config()["plugins"]
    assert "web-forage" in plugins["enabled"]
    assert "web-forage" not in plugins["disabled"]


def test_the_full_extract_tool_is_off() -> None:
    off = config()["agent"]["disabled_toolsets"]
    assert {"forage", "browser", "a2a", "computer_use"} <= set(off)


def test_hermes_looks_for_forage_where_it_listens(tmp_path: Path) -> None:
    [port] = group()["Networks"][0]["ReservedPorts"]
    written = (run_config_step(tmp_path) / ".env").read_text()
    shared = dict(line.split("=", 1) for line in written.splitlines() if "=" in line)
    for name in ("hermes", "dashboard"):
        own = tasks()[name]["Env"] or {}
        given = own.get("FORAGE_URL") or shared.get("FORAGE_URL") or "http://localhost:3672"
        address = urlsplit(given)
        assert address.scheme == "http"
        assert address.hostname in ("127.0.0.1", "localhost")
        assert address.port == port["Value"]
