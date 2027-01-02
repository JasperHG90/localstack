"""The MacBook that runs Hermes: who may start what there, and what a container reaches.

These read the role and render its templates. What macOS itself allows was measured on the
Mac: spikes macbook-node/1 to 4.
"""

import configparser
import json
import plistlib
import re
import subprocess
import zipfile
from pathlib import Path
from typing import Any

import jinja2
import pytest
import yaml

BOOTSTRAP = Path(__file__).parents[2] / "bootstrap"
ROLE = BOOTSTRAP / "roles" / "macos_node"
PRIVATE = {"10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16"}


def environment() -> jinja2.Environment:
    env = jinja2.Environment(undefined=jinja2.StrictUndefined, trim_blocks=True)
    env.filters["split"] = lambda text, separator: text.split(separator)
    return env


def inventory(name: str) -> configparser.ConfigParser:
    # Ansible repeats a host per variable, so the host and variable are the key together.
    parsed = configparser.ConfigParser(allow_no_value=True, strict=False, delimiters=("\n",))
    parsed.read_string((BOOTSTRAP / "inventory" / name).read_text())
    return parsed


def variables(**changed: Any) -> dict[str, Any]:
    """The role's defaults on top of group_vars, each resolved as Ansible would."""
    found: dict[str, Any] = yaml.safe_load(
        (BOOTSTRAP / "inventory" / "group_vars" / "all.yml").read_text()
    )
    found |= {"ansible_host": "192.0.2.1", "ansible_user": "someone", "inventory_hostname": "mac"}
    found |= {"macos_node_server_address": "192.0.2.2"} | changed
    for name, value in yaml.safe_load((ROLE / "defaults" / "main.yml").read_text()).items():
        if name not in changed:
            found[name] = resolve(value, found)
    return found


def resolve(value: Any, scope: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        return {key: resolve(item, scope) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(item, scope) for item in value]
    return environment().from_string(value).render(scope) if isinstance(value, str) else value


def template(name: str, **extra: Any) -> str:
    source = (ROLE / "templates" / name).read_text()
    return environment().from_string(source).render(variables() | extra)


def tasks() -> list[dict[str, Any]]:
    loaded: list[dict[str, Any]] = yaml.safe_load((ROLE / "tasks" / "main.yml").read_text())
    return loaded


def block(text: str, header: str) -> str:
    """The body of the first HCL or nftables block that starts with `header`."""
    start = text.index("{", text.index(header))
    depth = 0
    for offset, char in enumerate(text[start:]):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if depth == 0:
            return text[start + 1 : start + offset]
    raise AssertionError(f"{header} is not closed")


def lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def vm_script() -> str:
    [step] = yaml.safe_load(template("sandbox.yaml.j2"))["provision"]
    assert step["mode"] == "system"
    script: str = step["script"]
    return script


def vm_file(path: str) -> str:
    """What the VM's script writes to `path` with a heredoc."""
    found = re.search(rf"cat > {re.escape(path)} <<'EOF'\n(.*?)^EOF$", vm_script(), re.S | re.M)
    assert found, path
    return found[1]


def test_the_mac_is_only_in_its_own_inventory() -> None:
    own = inventory("macbook.ini")
    assert own.sections() == ["macbook"]
    entries = [entry.split() for entry in own["macbook"]]
    [name] = {entry[0] for entry in entries}
    [address] = [
        word.removeprefix("ansible_host=")
        for entry in entries
        for word in entry
        if word.startswith("ansible_host=")
    ]
    cluster = (BOOTSTRAP / "inventory" / "cluster.ini").read_text()
    assert name not in cluster
    assert not re.search(rf"{re.escape(address)}\b", cluster)
    plays = yaml.safe_load((BOOTSTRAP / "playbooks" / "configure_macbook.yml").read_text())
    for play in plays:
        roles = [role["role"] for role in play.get("roles", [])]
        if any(role.startswith("macos_") for role in roles):
            assert play["hosts"] == "macbook"
        else:
            assert play.get("hosts") != "macbook"


def test_the_client_joins_the_macbook_pool() -> None:
    client = lines(block(template("nomad.hcl.j2"), "\nclient {"))
    assert 'node_pool = "macbook"' in client


def test_a_service_gets_the_ipv4_address_hermes_listens_on() -> None:
    client = lines(block(template("nomad.hcl.j2"), "\nclient {"))
    assert 'preferred_address_family = "ipv4"' in client


def test_the_client_has_a_loopback_network() -> None:
    client = block(template("nomad.hcl.j2"), "\nclient {")
    assert lines(block(client, 'host_network "loopback"')) == ['cidr = "127.0.0.1/32"']


def test_nomad_and_the_vm_are_login_agents_of_the_user() -> None:
    assert "LaunchDaemons" not in (ROLE / "tasks" / "main.yml").read_text()
    [write] = [
        t for t in tasks() if t.get("loop") == "{{ macos_node_agents }}" and "become" not in t
    ]
    assert (
        write["ansible.builtin.template"]["dest"] == "/Library/LaunchAgents/{{ item.label }}.plist"
    )
    [load] = [t for t in tasks() if "launchctl bootstrap" in str(t.get("ansible.builtin.shell"))]
    assert load["become"] is False
    assert load["loop"] == "{{ macos_node_agents }}"
    script = load["ansible.builtin.shell"]["cmd"]
    assert "domain=gui/$(id -u)\n" in script
    assert set(re.findall(r'launchctl \w+ "(\$\w+)', script)) == {"$domain"}

    agents = variables()["macos_node_agents"]
    programs = {agent["label"].rsplit(".", 1)[1]: " ".join(agent["command"]) for agent in agents}
    assert set(programs) == {"nomad", "sandbox"}
    assert "/bin/nomad agent" in programs["nomad"]
    assert "/bin/limactl start --foreground" in programs["sandbox"]
    for agent in agents:
        plist = plistlib.loads(template("launchagent.plist.j2", item=agent).encode())
        assert plist["ProgramArguments"] == agent["command"]
        assert plist["RunAtLoad"] is True
        assert plist["KeepAlive"] is True
        assert plist["LimitLoadToSessionType"] == "Aqua"


def looped(task: dict[str, Any]) -> list[Any]:
    """The items a task runs for, or one None for a task without a loop."""
    name = str(task.get("loop", "")).strip("{} ")
    items: list[Any] = variables()[name] if name else [None]
    return items


def test_every_download_has_a_pinned_checksum() -> None:
    downloads = [
        {
            key: resolve(task["ansible.builtin.get_url"][key], variables(item=item))
            for key in ("url", "checksum")
        }
        for task in tasks()
        if "ansible.builtin.get_url" in task
        for item in looped(task)
    ]
    urls = " ".join(download["url"] for download in downloads)
    for program in ("node_exporter", "otelcol-contrib", "alloy"):
        assert f"/{program}" in urls
    assert "releases.hashicorp.com/nomad/" in urls
    assert "lima-vm/lima/releases" in urls
    pinned = re.compile(r"sha256:[0-9a-f]{64}")
    for download in downloads:
        assert pinned.fullmatch(download["checksum"]), download["url"]
    images = yaml.safe_load(template("sandbox.yaml.j2"))["images"]
    assert images
    for image in images:
        assert pinned.fullmatch(image["digest"]), image["location"]


def test_nomad_version_comes_from_hashistack_versions() -> None:
    [url] = [
        t["ansible.builtin.get_url"]["url"]
        for t in tasks()
        if "hashicorp" in str(t.get("ansible.builtin.get_url"))
    ]
    declared = variables()["hashistack_versions"]["nomad"].split("-")[0]
    assert f"/nomad/{declared}/nomad_{declared}_darwin_amd64.zip" in resolve(url, variables())
    moved = variables(hashistack_versions={"nomad": "9.8.7-1"})
    assert "/nomad/9.8.7/nomad_9.8.7_darwin_amd64.zip" in resolve(url, moved)


def test_the_vm_mounts_nothing_of_the_mac() -> None:
    assert yaml.safe_load(template("sandbox.yaml.j2"))["mounts"] == []


def test_containers_run_only_under_runsc() -> None:
    [written] = re.findall(
        r"^echo '(\{.*\})' \\\n\s*> /etc/docker/daemon\.json$", vm_script(), re.M
    )
    daemon = json.loads(written)
    assert daemon["default-runtime"] == "runsc"
    assert set(daemon["runtimes"]) == {"runsc"}
    docker = lines(block(template("nomad.hcl.j2"), 'plugin "docker"'))
    assert 'allow_runtimes = ["runsc"]' in docker


def test_containers_reach_only_three_ports_of_the_private_ranges() -> None:
    table = block(vm_file("/etc/nftables.d/sandbox-egress.nft"), "table inet sandbox_egress {")
    forward = lines(block(table, "chain forward"))
    assert forward[0].startswith("type filter hook forward")
    assert forward[1:] == [
        'iifname "docker0" jump fence',
        'iifname "ship0" jump ship_fence',
        'iifname "forage0" jump forage_fence',
    ]

    fence = lines(block(table, "chain fence"))
    accepts = [rule for rule in fence if rule.endswith("accept")]
    assert accepts == [
        "ct state established,related accept",
        "ip daddr 192.168.5.2 tcp dport { 1934, 1936, 3672 } accept",
    ]
    [private] = [rule for rule in fence if rule.startswith("ip daddr {")]
    assert fence.index(accepts[-1]) < fence.index(private)
    assert private.endswith("} drop")
    assert set(re.findall(r"[\d.]+/\d+", private)) == PRIVATE
    assert "meta nfproto ipv6 drop" in fence

    into_the_vm = lines(block(table, "chain input"))
    assert into_the_vm[0].startswith("type filter hook input")
    assert into_the_vm[1:] == ['iifname { "docker0", "ship0", "forage0" } ct state new drop']


def test_docker_needs_the_egress_rules() -> None:
    unit = lines(vm_file("/etc/systemd/system/sandbox-egress.service"))
    assert "ExecStart=/usr/sbin/nft -f /etc/nftables.d/sandbox-egress.nft" in unit
    drop_in = lines(vm_file("/etc/systemd/system/docker.service.d/sandbox-egress.conf"))
    assert "Requires=sandbox-egress.service" in drop_in
    assert "After=sandbox-egress.service" in drop_in


def test_the_mac_does_not_sleep() -> None:
    commands = [str(t.get("ansible.builtin.command", {}).get("cmd")) for t in tasks()]
    [power] = [command for command in commands if command.startswith("pmset -a")]
    assert "sleep 0" in power.split("disablesleep")[0]
    assert "disablesleep 1" in power


def shell(marker: str, **scope: Any) -> str:
    """The rendered script of the one shell task that contains `marker`."""
    [script] = [
        t["ansible.builtin.shell"]["cmd"]
        for t in tasks()
        if marker in str(t.get("ansible.builtin.shell"))
    ]
    rendered: str = resolve(script, scope)
    return rendered


@pytest.fixture
def launchd(tmp_path: Path) -> dict[str, Any]:
    """A launchctl that takes a moment to stop an agent, as the real one does, and logs calls."""
    fake = tmp_path / "path" / "launchctl"
    fake.parent.mkdir()
    fake.write_text(
        f"""#!/bin/bash
cd {tmp_path}
case $1 in
  print) [ -e stopping ] && {{ rm stopping loaded; exit 0; }}; [ -e loaded ];;
  bootout) echo bootout >> calls; touch stopping;;
  bootstrap) echo bootstrap >> calls; [ -e loaded ] && exit 5; touch loaded;;
esac
"""
    )
    fake.chmod(0o755)
    (tmp_path / "run").mkdir()
    watched = tmp_path / "watched"
    watched.write_text("one")
    agent = {"label": "an.agent", "command": ["x"], "files": [str(watched)]}
    script = shell("launchctl bootstrap", item=agent, macos_node_root=str(tmp_path))
    return {"script": script, "dir": tmp_path, "watched": watched}


def reload(launchd: dict[str, Any]) -> list[str]:
    calls = launchd["dir"] / "calls"
    calls.write_text("")
    subprocess.run(
        ["bash", "-c", launchd["script"]],
        check=True,
        env={"PATH": f"{launchd['dir'] / 'path'}:/usr/bin:/bin"},
    )
    made: list[str] = calls.read_text().split()
    return made


def test_a_login_agent_is_reloaded_only_when_a_file_it_reads_changed(
    launchd: dict[str, Any],
) -> None:
    assert reload(launchd) == ["bootstrap"]
    assert reload(launchd) == []
    launchd["watched"].write_text("two")
    assert reload(launchd) == ["bootout", "bootstrap"]
    assert reload(launchd) == []
    (launchd["dir"] / "loaded").unlink()
    assert reload(launchd) == ["bootstrap"]


def test_every_file_a_login_agent_reads_is_watched() -> None:
    scope = variables()
    root = scope["macos_node_root"]
    agents = {agent["label"]: agent for agent in scope["macos_node_agents"]}
    for label, agent in agents.items():
        assert f"/Library/LaunchAgents/{label}.plist" in agent["files"]
    nomad = agents["nl.orangecluster.nomad"]["files"]
    assert {f"{root}/bin/nomad", f"{root}/etc/nomad.hcl"} <= set(nomad)


def test_nomad_is_unpacked_when_another_version_is_installed(tmp_path: Path) -> None:
    (tmp_path / "bin").mkdir()
    for version in ("1.0.0", "2.0.0"):
        with zipfile.ZipFile(tmp_path / f"nomad-{version}.zip", "w") as archive:
            entry = zipfile.ZipInfo("nomad")
            entry.external_attr = 0o755 << 16
            archive.writestr(entry, f"#!/bin/sh\necho Nomad v{version}\n")

    def unpack(version: str) -> tuple[bool, str]:
        script = shell("unzip", macos_node_root=str(tmp_path), macos_node_nomad_version=version)
        ran = subprocess.run(["bash", "-c", script], check=True, capture_output=True, text=True)
        installed = subprocess.check_output([tmp_path / "bin" / "nomad"], text=True).strip()
        return "unpacked" in ran.stdout, installed

    assert unpack("2.0.0") == (True, "Nomad v2.0.0")
    assert unpack("2.0.0") == (False, "Nomad v2.0.0")
    assert unpack("1.0.0") == (True, "Nomad v1.0.0")


def test_a_half_unpacked_lima_is_replaced(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "bin").mkdir(parents=True)
    (source / "bin" / "limactl").write_text("whole")
    subprocess.run(["tar", "czf", tmp_path / "lima-1.tar.gz", "-C", source, "bin"], check=True)
    (tmp_path / "lima-1").mkdir()
    (tmp_path / "lima-1" / "half").touch()
    script = shell("tar xzf", macos_node_root=str(tmp_path), macos_node_lima_version="1")

    for expected in ("unpacked", ""):
        ran = subprocess.run(["bash", "-c", script], check=True, capture_output=True, text=True)
        assert ran.stdout.strip() == expected
        assert (tmp_path / "lima-1" / "bin" / "limactl").read_text() == "whole"
        assert not (tmp_path / "lima-1" / "half").exists()


def test_a_deleted_vm_is_not_made_again_from_limas_default(tmp_path: Path) -> None:
    """Lima's own default mounts the user's home folder."""
    [agent] = [
        a for a in variables()["macos_node_agents"] if a["label"] == "nl.orangecluster.sandbox"
    ]
    ran = subprocess.run(agent["command"], env={"HOME": str(tmp_path)}, capture_output=True)
    assert b"limactl" not in ran.stderr
    assert ran.returncode == 1
