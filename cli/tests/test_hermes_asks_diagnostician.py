"""Hermes's one tool for asking the cluster maintainer, and where it can call.

The plugin was loaded in the real Hermes image once (spike:hermes-asks-diagnostician/2).
"""

import hashlib
import json
import re
import tarfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.test_agentgateway import APPS, REPO_ROOT, SERVICES, _block
from tests.test_hermes_on_macbook import config_step

AGENT = "/a2a/cluster-diagnostician"
OURS = ["ask_analyst", "ask_diagnostician", "ask_maintainer", "github_triage", "mac_tools_guard"]
TASK = {"status": {"state": "TASK_STATE_COMPLETED"}, "artifacts": [{"parts": [{"text": "Cause"}]}]}
FAILED = {"status": {"state": "TASK_STATE_FAILED", "message": {"parts": [{"text": "It broke"}]}}}


class Gateway(BaseHTTPRequestHandler):
    status = 200
    reply: Any = {}
    seen: list[tuple[str, str | None, Any]] = []

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.seen.append((self.path, self.headers["a2a-version"], body))
        answer = json.dumps(self.reply).encode()
        self.send_response(self.status)
        self.send_header("content-length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *_: Any) -> None:
        pass


class Hermes:
    """What a plugin gets from Hermes when it registers."""

    def register_tool(self, **tool: Any) -> None:
        self.tool = tool


@contextmanager
def loaded(name: str) -> Iterator[dict[str, Any]]:
    """The tool of one of Hermes's plugins, with a made-up gateway behind it."""
    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Gateway.status, Gateway.reply, Gateway.seen = 200, {"result": {"task": TASK}}, []
    source = (SERVICES / "hermes" / f"{name}.py").read_text()
    plugin: dict[str, Any] = {}
    exec(source.replace("${llm_proxy_port}", str(server.server_port)), plugin)
    hermes = Hermes()
    plugin["register"](hermes)
    try:
        yield hermes.tool
    finally:
        server.shutdown()


@pytest.fixture
def tool() -> Iterator[dict[str, Any]]:
    with loaded("ask_diagnostician") as found:
        yield found


def test_a_question_goes_to_the_diagnostician(tool: dict[str, Any]) -> None:
    answer = json.loads(tool["handler"]({"question": "why is web down?"}, task_id="t"))
    assert answer == {"state": "TASK_STATE_COMPLETED", "answer": "Cause"}
    [(path, version, body)] = Gateway.seen
    assert (path, version, body["method"]) == (AGENT, "1.0", "SendMessage")
    assert body["params"]["message"]["parts"] == [{"text": "why is web down?"}]


def test_the_model_cannot_name_another_address(tool: dict[str, Any]) -> None:
    assert list(tool["schema"]["parameters"]["properties"]) == ["question"]
    tool["handler"]({"question": "q", "url": "http://127.0.0.1:1/", "agent": "x"})
    assert [path for path, _, _ in Gateway.seen] == [AGENT]


@pytest.mark.parametrize(
    ("status", "reply", "said"),
    [
        (200, {"result": {"task": FAILED}}, "It broke"),
        (503, {}, "HTTP 503. Its board or program is down."),
        (403, {}, "HTTP 403."),
        (200, {"error": {"code": -32600, "message": "too long"}}, "too long"),
        (200, {"result": None}, "no answer"),
    ],
)
def test_a_failure_is_told_to_the_model(
    tool: dict[str, Any], status: int, reply: Any, said: str
) -> None:
    Gateway.status, Gateway.reply = status, reply
    assert said in tool["handler"]({"question": "q"})


def test_an_empty_question_is_not_sent(tool: dict[str, Any]) -> None:
    assert "error" in json.loads(tool["handler"]({}))
    assert Gateway.seen == []


def test_hermes_loads_the_tools_and_waits_for_a_whole_diagnosis() -> None:
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    config = yaml.safe_load(text)
    job = (SERVICES / "hermes.hcl").read_text()
    copy = (
        "cp -r approval_no_fallback ask_analyst ask_diagnostician ask_maintainer github_triage"
        " mac_tools_guard /opt/data/plugins/\n"
    )
    assert copy in job
    assert set(OURS) <= set(config["plugins"]["enabled"])
    for name in OURS:
        assert re.search(rf'\$\{{{name}\}}\nEOF\n\n +destination = "local/{name}/__init__.py"', job)
        assert re.search(
            rf'\$\{{{name}_yaml\}}\nEOF\n\n +destination = "local/{name}/plugin.yaml"', job
        )
    waits = (SERVICES / "hermes" / "ask_diagnostician.py").read_text()
    assert "SECONDS = 570" in waits
    assert min(config["timeouts"]["tools"].values()) > 570


def test_upstreams_open_a2a_tools_stay_off() -> None:
    """They call any address beside Hermes's tokens, and a cron job names its own toolsets."""
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    assert "a2a" in yaml.safe_load(text)["agent"]["disabled_toolsets"]


def test_the_gateway_lets_hermes_ask_three_agents() -> None:
    services = (APPS / "services.tf").read_text()
    assert f'program = "diagnostician", path = "{AGENT}"' in services
    assert 'program = "orchestrator", path = "/a2a/cluster-maintainer"' in services
    callers = _block(
        (APPS / "variables.tf").read_text(), 'variable "cluster_maintainer_a2a_callers" {'
    )
    lists = dict(line.split("=") for line in callers.splitlines() if '["' in line)
    assert [name.strip() for name, who in lists.items() if '"hermes"' in who] == [
        "analyst",
        "diagnostician",
        "orchestrator",
    ]


# --- the plugins from NousResearch/hermes-labs-plugins

COMMIT = "114e41d364297704c6da20bb7ca611fed70fe5d2"
ARCHIVE = f"https://github.com/NousResearch/hermes-labs-plugins/archive/{COMMIT}.tar.gz"
ARCHIVE_SHA256 = "4a59e5e9dc0957df648afeabc14290063463257ffebc842db4de3281271971f8"
PAGES = {
    "slop-sans": "950fbe1187b9470c4e2340a62331fc81f15ff1177f42015c00aef7e35efef67b",
    "market-desk": "77ad0c6f9eadcf797fdd3e8d17cae84700dc01741c0633d16ec3663ae4c6e432",
}
DEPLOYED = ("inbox", "market-desk")
HOW_TO = REPO_ROOT / "docs" / "how-to" / "add-plugin-pages-to-hermes-desktop.md"


class Deploy:
    """Runs the job's setup script with a made-up archive and a curl that gives it."""

    repository, sha256 = "hermes-labs-plugins", ARCHIVE_SHA256

    def __init__(self, folder: Path) -> None:
        self.folder, self.plugins = folder, folder / "data" / "plugins"
        self.archive, self.asked = folder / "labs.tar.gz", folder / "asked"
        source = folder / "source" / f"hermes-labs-plugins-{COMMIT}"
        for name in (*DEPLOYED, "slop-sans"):
            (source / name / "desktop").mkdir(parents=True)
            (source / name / "__init__.py").write_text(f"# {name}, new\n")
            (source / name / "desktop" / "plugin.js").write_text(f"// {name}\n")
        with tarfile.open(self.archive, "w:gz") as archive:
            archive.add(source, arcname=source.name)
        self.source = source

    def earlier(self) -> dict[str, bytes]:
        for name in DEPLOYED:
            (self.plugins / name).mkdir(parents=True)
            (self.plugins / name / "__init__.py").write_text(f"# {name}, old\n")
            (self.plugins / name / "gone.py").write_text("# only in the old one\n")
        return self.installed()

    def run(self, *, fails: bool = False, changed: bool = False) -> str:
        curl = f"""#!/bin/sh
echo "$@" >> '{self.asked}'
case "$*" in *{self.repository}*) ;; *) exit 22 ;; esac
{"exit 22" if fails else ""}
while [ $# -gt 0 ]; do
  [ "$1" = -o ] && exec cp '{self.archive}' "$2"
  shift
done
exec cat '{self.archive}'
"""
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        swap = ("", "") if changed else (self.sha256, digest)
        return config_step(self.folder, curl, swap)[1]

    def installed(self) -> dict[str, bytes]:
        return files(self.plugins, *DEPLOYED, "slop-sans")


def files(folder: Path, *names: str) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for name in names
        for path in (folder / name).rglob("*")
        if path.is_file()
    }


@pytest.fixture
def deploy(tmp_path: Path) -> Deploy:
    return Deploy(tmp_path)


def test_the_setup_script_copies_inbox_and_market_desk(deploy: Deploy) -> None:
    deploy.earlier()
    deploy.run()
    assert deploy.installed() == files(deploy.source, *DEPLOYED)


def test_the_plugins_come_from_the_pinned_commit(deploy: Deploy) -> None:
    deploy.run()
    asked = re.findall(r"https://\S*hermes-labs-plugins\S*", deploy.asked.read_text())
    assert asked == [ARCHIVE]
    checked = re.findall(r"\b[0-9a-f]{64}\b", (SERVICES / "hermes.hcl").read_text())
    assert ARCHIVE_SHA256 in checked


@pytest.mark.parametrize("earlier", [True, False])
@pytest.mark.parametrize("problem", ["fails", "changed"])
def test_the_setup_script_finishes_without_the_plugins(
    deploy: Deploy, problem: str, earlier: bool
) -> None:
    if earlier:
        deploy.earlier()
    said = deploy.run(**{problem: True})
    assert "hermes: config sync complete" in said
    assert re.search(r"WARN.*hermes-labs-plugins", said)


def test_a_failed_download_keeps_the_last_plugins(deploy: Deploy) -> None:
    before = deploy.earlier()
    deploy.run(fails=True)
    assert ARCHIVE in deploy.asked.read_text()
    assert deploy.installed() == before


def test_a_changed_archive_is_not_used(deploy: Deploy) -> None:
    before = deploy.earlier()
    deploy.run(changed=True)
    assert ARCHIVE in deploy.asked.read_text()
    assert deploy.installed() == before


def test_inbox_and_market_desk_are_on() -> None:
    text = (SERVICES / "hermes" / "config.yaml").read_text().replace("${runtime_ssh_port}", "1")
    enabled = yaml.safe_load(text)["plugins"]["enabled"]
    ours = ["approval_no_fallback", "web-forage", "loop-harness", "kmctl", "heartbeat2"]
    assert sorted(enabled) == sorted([*OURS, *DEPLOYED, *ours])


def test_market_desk_is_only_beside_the_guard(deploy: Deploy) -> None:
    deploy.run()
    data = deploy.plugins.parent
    homes = [data, data / "profiles" / "triage", data / "profiles" / "ship"]
    assert [home for home in homes if (home / "plugins" / "market-desk").exists()] == [data]
    assert (data / "plugins" / "mac_tools_guard" / "__init__.py").is_file()


def how_to_code() -> list[str]:
    return re.findall(r"^```\w*\n(.*?)^```", HOW_TO.read_text(), re.M | re.S)


def test_the_how_to_takes_the_pages_of_the_deployed_commit() -> None:
    [block] = [code for code in how_to_code() if "plugin.js" in code]
    assert f"commit={COMMIT}\n" in block
    assert f"for plugin in {' '.join(PAGES)}; do" in block
    assert "hermes-labs-plugins/$commit/$plugin/desktop/plugin.js" in block
    assert "desktop-plugins/$plugin/plugin.js" in block
    for plugin, digest in PAGES.items():
        assert f"{digest}  {plugin}.js" in block


def test_the_how_to_builds_the_data_tools_of_the_live_hermes() -> None:
    lines = [line for code in how_to_code() for line in code.splitlines()]
    builds = [line for line in lines if "market-desk setup" in line]
    assert builds and all("HERMES_HOME=/opt/data" in line for line in builds)


# --- the plugin anpicasso/hermes-jev-approvals

JEV_COMMIT = "f4e2d75bf14b13b2336464a5baeb3c11e967ad36"
JEV_ARCHIVE = f"https://github.com/anpicasso/hermes-jev-approvals/archive/{JEV_COMMIT}.tar.gz"
JEV_SHA256 = "319904ce31df1dafa748751bb37b30f8ed4aae8eac7cea235ae52f01eabbc2fd"


class JevDeploy(Deploy):
    repository, sha256 = "hermes-jev-approvals", JEV_SHA256

    def __init__(self, folder: Path) -> None:
        self.folder, self.plugins = folder, folder / "data" / "plugins"
        self.archive, self.asked = folder / "jev.tar.gz", folder / "asked"
        source = folder / "source" / f"hermes-jev-approvals-{JEV_COMMIT}"
        (source / "plugin" / "tests").mkdir(parents=True)
        for name in ("__init__.py", "plugin.yaml", "tests/test_it.py"):
            (source / "plugin" / name).write_text(f"# {name}, new\n")
        (source / "README.md").write_text("outside the plugin\n")
        with tarfile.open(self.archive, "w:gz") as archive:
            archive.add(source, arcname=source.name)
        self.source = source / "plugin"

    def earlier(self) -> dict[str, bytes]:
        (self.plugins / "jev-approvals").mkdir(parents=True)
        for name in ("__init__.py", "gone.py"):
            (self.plugins / "jev-approvals" / name).write_text(f"# {name}, old\n")
        return self.installed()

    def installed(self) -> dict[str, bytes]:
        return files(self.plugins / "jev-approvals", ".")


@pytest.fixture
def jev(tmp_path: Path) -> JevDeploy:
    return JevDeploy(tmp_path)


def test_the_setup_script_copies_jev_approvals(jev: JevDeploy) -> None:
    jev.earlier()
    jev.run()
    assert jev.installed() == files(jev.source, ".")
    assert {"__init__.py", "plugin.yaml"} <= set(jev.installed())


def test_jev_approvals_comes_from_the_pinned_commit(jev: JevDeploy) -> None:
    jev.run()
    assert re.findall(r"https://\S*hermes-jev-approvals\S*", jev.asked.read_text()) == [JEV_ARCHIVE]
    checked = re.findall(r"\b[0-9a-f]{64}\b", (SERVICES / "hermes.hcl").read_text())
    assert {ARCHIVE_SHA256, JEV_SHA256} <= set(checked)


@pytest.mark.parametrize("earlier", [True, False])
@pytest.mark.parametrize("problem", ["fails", "changed"])
def test_the_setup_script_finishes_without_jev_approvals(
    jev: JevDeploy, problem: str, earlier: bool
) -> None:
    if earlier:
        jev.earlier()
    said = jev.run(**{problem: True})
    assert "hermes: config sync complete" in said
    assert re.search(r"WARN.*hermes-jev-approvals", said)


def test_a_failed_download_keeps_the_last_jev_approvals(jev: JevDeploy) -> None:
    before = jev.earlier()
    jev.run(fails=True)
    assert JEV_ARCHIVE in jev.asked.read_text()
    assert jev.installed() == before


@pytest.mark.parametrize("earlier", [True, False])
def test_a_changed_jev_approvals_is_not_used(jev: JevDeploy, earlier: bool) -> None:
    before = jev.earlier() if earlier else {}
    jev.run(changed=True)
    assert JEV_ARCHIVE in jev.asked.read_text()
    assert jev.installed() == before
    assert (jev.plugins / "jev-approvals").exists() == earlier
    new = {path.read_bytes() for path in jev.source.rglob("*") if path.is_file()}
    assert not new & {path.read_bytes() for path in jev.plugins.rglob("*") if path.is_file()}


# --- the plugin electricsheephq/heartbeat2

HEARTBEAT_COMMIT = "2caa79e6e8e94736808183356e04c2b188f82a64"
HEARTBEAT_ARCHIVE = (
    f"https://github.com/electricsheephq/heartbeat2/archive/{HEARTBEAT_COMMIT}.tar.gz"
)
HEARTBEAT_SHA256 = "80a3f050d7b88132d23122f4323735a5d189bfe828afe377929d7c37dd1fdc86"


class HeartbeatDeploy(Deploy):
    repository, sha256 = "heartbeat2", HEARTBEAT_SHA256

    def __init__(self, folder: Path) -> None:
        self.folder, self.plugins = folder, folder / "data" / "plugins"
        self.archive, self.asked = folder / "heartbeat.tar.gz", folder / "asked"
        self.source = folder / "source" / f"heartbeat2-{HEARTBEAT_COMMIT}"
        (self.source / "heartbeat2").mkdir(parents=True)
        for name in ("__init__.py", "plugin.yaml", "heartbeat2/tool.py"):
            (self.source / name).write_text(f"# {name}, new\n")
        with tarfile.open(self.archive, "w:gz") as archive:
            archive.add(self.source, arcname=self.source.name)

    def earlier(self) -> dict[str, bytes]:
        (self.plugins / "heartbeat2").mkdir(parents=True)
        for name in ("__init__.py", "gone.py"):
            (self.plugins / "heartbeat2" / name).write_text(f"# {name}, old\n")
        return self.installed()

    def installed(self) -> dict[str, bytes]:
        return files(self.plugins / "heartbeat2", ".")


@pytest.fixture
def heartbeat(tmp_path: Path) -> HeartbeatDeploy:
    return HeartbeatDeploy(tmp_path)


def test_the_setup_script_copies_heartbeat2(heartbeat: HeartbeatDeploy) -> None:
    heartbeat.earlier()
    heartbeat.run()
    assert heartbeat.installed() == files(heartbeat.source, ".")
    assert set(heartbeat.installed()) == {"__init__.py", "plugin.yaml", "heartbeat2/tool.py"}


def test_heartbeat2_comes_from_the_pinned_commit(heartbeat: HeartbeatDeploy) -> None:
    heartbeat.run()
    asked = re.findall(r"https://\S*heartbeat2\S*", heartbeat.asked.read_text())
    assert asked == [HEARTBEAT_ARCHIVE]
    assert HEARTBEAT_SHA256 in (SERVICES / "hermes.hcl").read_text()


@pytest.mark.parametrize("earlier", [True, False])
@pytest.mark.parametrize("problem", ["fails", "changed"])
def test_the_setup_script_finishes_without_heartbeat2(
    heartbeat: HeartbeatDeploy, problem: str, earlier: bool
) -> None:
    if earlier:
        heartbeat.earlier()
    said = heartbeat.run(**{problem: True})
    assert "hermes: config sync complete" in said
    assert re.search(r"WARN.*heartbeat2", said)


def test_a_failed_download_keeps_the_last_heartbeat2(heartbeat: HeartbeatDeploy) -> None:
    before = heartbeat.earlier()
    heartbeat.run(fails=True)
    assert HEARTBEAT_ARCHIVE in heartbeat.asked.read_text()
    assert heartbeat.installed() == before


@pytest.mark.parametrize("earlier", [True, False])
def test_a_changed_heartbeat2_is_not_used(heartbeat: HeartbeatDeploy, earlier: bool) -> None:
    before = heartbeat.earlier() if earlier else {}
    heartbeat.run(changed=True)
    assert HEARTBEAT_ARCHIVE in heartbeat.asked.read_text()
    assert heartbeat.installed() == before
    assert (heartbeat.plugins / "heartbeat2").exists() == earlier
    new = {path.read_bytes() for path in heartbeat.source.rglob("*") if path.is_file()}
    assert not new & {p.read_bytes() for p in heartbeat.plugins.rglob("*") if p.is_file()}


def test_only_the_main_profile_gets_heartbeat2(heartbeat: HeartbeatDeploy) -> None:
    heartbeat.run()
    data = heartbeat.plugins.parent
    assert (data / "plugins" / "heartbeat2").is_dir()
    for profile in ("triage", "ship"):
        home = data / "profiles" / profile
        assert not (home / "plugins" / "heartbeat2").exists()
        assert "heartbeat2" not in (home / "config.yaml").read_text()
