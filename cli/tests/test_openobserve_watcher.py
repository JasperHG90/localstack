"""The openobserve-watcher job: a periodic check from jetson-orin-nano that
posts to Telegram when OpenObserve goes down or comes back.

The jobspec and Terraform tests read the files as text. The state tests run
the real check script against a local HTTP server that plays both
OpenObserve's /healthz and the Telegram Bot API.
"""

import re
import shutil
import socket
import subprocess
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INFRA = REPO_ROOT / "deployments" / "infrastructure"
APPS = REPO_ROOT / "deployments" / "applications"
JOBSPEC = APPS / "services" / "openobserve-watcher.hcl"
SCRIPT = APPS / "services" / "openobserve-watcher" / "check.sh"
TOKEN = "123456:fake-token"


def _block(text: str, header: str) -> str:
    """Return the brace-delimited block that starts at `header`."""
    start = text.find(header)
    assert start >= 0, f"no block starting with {header!r}"
    depth = 0
    for i in range(text.index("{", start), len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start : i + 1]
    pytest.fail(f"unclosed block {header!r}")


def _tf(root: Path) -> str:
    return "\n".join(p.read_text() for p in sorted(root.glob("*.tf")))


@pytest.fixture(scope="module")
def jobspec() -> str:
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def job_resource() -> str:
    return _block((APPS / "services.tf").read_text(), 'resource "nomad_job" "openobserve_watcher"')


# --- schedule, placement, image -------------------------------------------


def test_schedule_is_periodic_every_five_minutes_without_overlap(jobspec: str) -> None:
    assert re.search(r'type\s*=\s*"batch"', jobspec)
    periodic = _block(jobspec, "periodic {")
    assert re.search(r'crons\s*=\s*\["\*/5 \* \* \* \*"\]', periodic)
    assert re.search(r"prohibit_overlap\s*=\s*true", periodic)


def test_schedule_failed_run_is_not_restarted_inside_its_period(jobspec: str) -> None:
    assert re.search(r"restart\s*\{\s*attempts\s*=\s*0", jobspec)
    assert re.search(r"reschedule\s*\{\s*attempts\s*=\s*0", jobspec)


def test_placement_is_pinned_to_jetson_orin_nano(jobspec: str) -> None:
    constraint = _block(jobspec, "constraint {")
    assert "attr.unique.hostname" in constraint
    assert re.search(r'value\s*=\s*"jetson-orin-nano"', constraint)


def test_image_is_pinned_by_digest_and_runs_as_root_on_the_host_network(jobspec: str) -> None:
    task = _block(jobspec, 'task "check"')
    assert re.search(r'image\s*=\s*"docker\.io/curlimages/curl@sha256:[0-9a-f]{64}"', task)
    assert re.search(r'network_mode\s*=\s*"host"', task)
    assert re.search(r'^\s*user\s*=\s*"root"', task, re.M)


# --- volume ----------------------------------------------------------------


def test_volume_is_a_mkdir_host_volume_on_jetson_in_the_infrastructure_root() -> None:
    volume = _block(
        (INFRA / "services.tf").read_text(),
        'resource "nomad_dynamic_host_volume" "openobserve_watcher_state"',
    )
    assert re.search(r'name\s*=\s*"openobserve_watcher_state"', volume)
    assert re.search(r'plugin_id\s*=\s*"mkdir"', volume)
    assert re.search(r'value\s*=\s*"jetson-orin-nano"', volume)


def test_volume_is_not_declared_in_the_applications_root() -> None:
    assert "nomad_dynamic_host_volume" not in _tf(APPS)


def test_volume_is_mounted_where_the_script_keeps_its_state(jobspec: str) -> None:
    volume = _block(jobspec, 'volume "state"')
    assert re.search(r'type\s*=\s*"host"', volume)
    assert re.search(r'source\s*=\s*"openobserve_watcher_state"', volume)
    mount = _block(jobspec, "volume_mount {")
    assert re.search(r'volume\s*=\s*"state"', mount)
    assert re.search(r'destination\s*=\s*"/state"', mount)
    assert re.search(r'STATE_FILE\s*=\s*"/state/', jobspec)


# --- token and secret --------------------------------------------------------


def test_token_template_reads_the_watchers_own_path(jobspec: str, job_resource: str) -> None:
    template = _block(jobspec, "template {\n        data = <<-EOF\nurl")
    assert '{{ with secret "${telegram_secret}" }}{{ .Data.data.bot_token }}{{ end }}' in template
    assert re.search(r'destination\s*=\s*"secrets/telegram\.curl"', template)
    assert re.search(
        r"telegram_secret\s*=\s*vault_kv_secret_v2\.openobserve_watcher_telegram\.path",
        job_resource,
    )


def test_token_reaches_curl_only_through_a_config_file() -> None:
    script = SCRIPT.read_text()
    assert '-K "$TELEGRAM_CONFIG"' in script
    assert "bot_token" not in script and "api.telegram.org" not in script


def test_token_never_appears_in_args_or_command(jobspec: str) -> None:
    for header in ("config {", "env {"):
        block = _block(jobspec, header)
        assert "telegram_secret" not in block and "{{" not in block
        assert "bot_token" not in block and "api.telegram.org" not in block
    assert jobspec.count("${telegram_secret}") == 1, "the token path is read outside its template"
    assert re.search(r'TELEGRAM_CONFIG\s*=\s*"/secrets/telegram\.curl"', _block(jobspec, "env {"))


def test_token_copy_is_write_only_from_an_ephemeral_read() -> None:
    secrets = (APPS / "secrets.tf").read_text()
    read = _block(secrets, 'ephemeral "vault_kv_secret_v2" "alert_bot_telegram"')
    assert re.search(r'name\s*=\s*"default/alerting/telegram"', read)
    write = _block(secrets, 'resource "vault_kv_secret_v2" "openobserve_watcher_telegram"')
    assert re.search(r'name\s*=\s*"default/openobserve-watcher/telegram"', write)
    assert re.search(r"data_json_wo\s*=", write)
    assert re.search(r"data_json_wo_version\s*=", write)
    assert "ephemeral.vault_kv_secret_v2.alert_bot_telegram.data.bot_token" in write
    assert not re.search(r"\bdata_json\s*=", write)


def test_secret_chat_id_comes_from_the_variable(jobspec: str, job_resource: str) -> None:
    assert re.search(r"telegram_alert_chat_id\s*=\s*var\.telegram_alert_chat_id", job_resource)
    assert re.search(r'TELEGRAM_CHAT_ID\s*=\s*"\$\{telegram_alert_chat_id\}"', jobspec)


def test_secret_script_is_the_file_in_the_repo(jobspec: str, job_resource: str) -> None:
    assert 'file("${path.module}/services/openobserve-watcher/check.sh")' in job_resource
    assert "${check_script}" in jobspec
    script = SCRIPT.read_text()
    assert "${" not in script and "{{" not in script and "%{" not in script


# --- state transitions, against a real script and a fake server ------------


@dataclass
class Fake:
    """What the fake server answers and what it was sent."""

    healthz_status: int = 200
    telegram_status: int = 200
    messages: list[dict[str, list[str]]] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)


@pytest.fixture
def fake() -> Iterator[tuple[Fake, int]]:
    state = Fake()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(state.healthz_status if self.path == "/healthz" else 404)
            self.end_headers()

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            state.paths.append(self.path)
            if state.telegram_status == 200:
                state.messages.append(parse_qs(body))
            self.send_response(state.telegram_status)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, server.server_address[1]
    server.shutdown()


@dataclass
class Watcher:
    """Runs check.sh with the environment the jobspec gives it."""

    env: dict[str, str]
    state_file: Path

    def run(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(SCRIPT)], env=self.env, capture_output=True, text=True, timeout=60
        )


@pytest.fixture
def watcher(fake: tuple[Fake, int], tmp_path: Path) -> Watcher:
    assert shutil.which("curl"), "the state tests need curl"
    _, port = fake
    config = tmp_path / "telegram.curl"
    config.write_text(f'url = "http://127.0.0.1:{port}/bot{TOKEN}/sendMessage"\n')
    state_file = tmp_path / "state"
    env = {
        "PATH": "/usr/bin:/bin",
        "HEALTHZ_URL": f"http://127.0.0.1:{port}/healthz",
        "STATE_FILE": str(state_file),
        "TELEGRAM_CONFIG": str(config),
        "TELEGRAM_CHAT_ID": "42",
    }
    return Watcher(env, state_file)


def _texts(state: Fake) -> list[str]:
    return [m["text"][0] for m in state.messages]


def _stored(watcher: Watcher) -> str | None:
    return watcher.state_file.read_text().strip() if watcher.state_file.exists() else None


def test_state_missing_file_counts_as_up_and_sends_nothing(
    fake: tuple[Fake, int], watcher: Watcher
) -> None:
    state, _ = fake
    assert watcher.run().returncode == 0
    assert state.messages == []
    assert _stored(watcher) in (None, "up")


def test_state_down_then_quiet_then_back(fake: tuple[Fake, int], watcher: Watcher) -> None:
    state, _ = fake

    state.healthz_status = 500
    assert watcher.run().returncode == 0
    assert _texts(state) == ["[watcher] OpenObserve is down"]
    assert state.messages[0]["chat_id"] == ["42"]
    assert state.paths == [f"/bot{TOKEN}/sendMessage"]
    assert _stored(watcher) == "down"

    assert watcher.run().returncode == 0
    assert len(state.messages) == 1, "a second run while down must stay quiet"

    state.healthz_status = 200
    assert watcher.run().returncode == 0
    assert _texts(state) == ["[watcher] OpenObserve is down", "[watcher] OpenObserve is back"]
    assert _stored(watcher) == "up"

    assert watcher.run().returncode == 0
    assert len(state.messages) == 2, "a second run while up must stay quiet"


def test_state_unreachable_healthz_counts_as_down(fake: tuple[Fake, int], watcher: Watcher) -> None:
    state, _ = fake
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        watcher.env["HEALTHZ_URL"] = f"http://127.0.0.1:{unused.getsockname()[1]}/healthz"
        result = watcher.run()
    assert result.returncode == 0, result.stderr
    assert _texts(state) == ["[watcher] OpenObserve is down"]


def test_state_is_kept_when_telegram_refuses_the_message(
    fake: tuple[Fake, int], watcher: Watcher
) -> None:
    state, _ = fake
    state.healthz_status = 500
    state.telegram_status = 500

    assert watcher.run().returncode != 0
    assert _stored(watcher) in (None, "up")

    state.telegram_status = 200
    assert watcher.run().returncode == 0
    assert _texts(state) == ["[watcher] OpenObserve is down"]
    assert _stored(watcher) == "down"


def test_state_run_fails_when_the_state_file_cannot_be_written(
    fake: tuple[Fake, int], watcher: Watcher, tmp_path: Path
) -> None:
    state, _ = fake
    state.healthz_status = 500
    watcher.env["STATE_FILE"] = str(tmp_path / "missing-dir" / "state")
    result = watcher.run()
    assert result.returncode != 0, "an unwritten state would resend every run"


def test_state_script_never_traces_its_commands() -> None:
    assert not re.search(r"^\s*set\s+-\w*x", SCRIPT.read_text(), re.M)
