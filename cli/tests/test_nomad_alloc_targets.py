"""Tests for the Alloy job's nomad-allocs poller.

Eval row r2 of loop ticket `nomad-log-job-label`. The poller asks the Nomad
Task API socket for its node's allocations and writes them as a Prometheus
file-SD target file, which Alloy's discovery.file feeds to loki.enrich. These
tests run it against a real HTTP server on a Unix socket in a temp dir.
"""

import importlib.util
import json
import socketserver
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qs, urlsplit

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "deployments"
    / "infrastructure"
    / "services"
    / "alloy"
    / "nomad_alloc_targets.py"
)
NODE_ID = "0b6c1e4e-1111-2222-3333-444455556666"
TOKEN = "invented-workload-token"
ALLOCS = [
    {"ID": "bbbb0000-0000-0000-0000-000000000002", "JobID": "invented-gate", "NodeID": NODE_ID},
    {"ID": "aaaa0000-0000-0000-0000-000000000001", "JobID": "invented-web", "NodeID": NODE_ID},
]


@pytest.fixture(scope="module")
def poller() -> ModuleType:
    spec = importlib.util.spec_from_file_location("nomad_alloc_targets", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeNomad:
    """What the fake Task API answers, and the requests it saw."""

    def __init__(self) -> None:
        self.status = 200
        self.statuses: list[int] = []
        self.body: bytes = json.dumps(ALLOCS).encode()
        self.requests: list[tuple[str, dict[str, str]]] = []


@pytest.fixture
def nomad(tmp_path: Path) -> Iterator[tuple[FakeNomad, Path]]:
    state = FakeNomad()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            state.requests.append((self.path, dict(self.headers.items())))
            status = state.statuses.pop(0) if state.statuses else state.status
            self.send_response(status)
            self.send_header("Content-Length", str(len(state.body)))
            self.end_headers()
            self.wfile.write(state.body)

        def address_string(self) -> str:
            return "unix"

        def log_message(self, format: str, *args: object) -> None:
            pass

    sock = tmp_path / "api.sock"
    server = socketserver.UnixStreamServer(str(sock), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, sock
    server.shutdown()
    server.server_close()


def _run_once(poller: ModuleType, sock: Path, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(poller, "SOCKET", str(sock))
    monkeypatch.setattr(poller, "OUT", str(out))
    monkeypatch.setenv("NODE_ID", NODE_ID)
    monkeypatch.setenv("NOMAD_TOKEN", TOKEN)
    monkeypatch.setattr("sys.argv", ["nomad_alloc_targets.py", "--once"])
    poller.main()


def test_request_carries_the_token_the_node_filter_and_no_task_states(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, sock = nomad
    _run_once(poller, sock, tmp_path / "targets.json", monkeypatch)
    [(path, headers)] = state.requests
    url = urlsplit(path)
    assert url.path == "/v1/allocations"
    assert parse_qs(url.query) == {"filter": [f'NodeID == "{NODE_ID}"'], "task_states": ["false"]}
    assert headers["X-Nomad-Token"] == TOKEN


def test_file_holds_one_target_per_alloc_with_its_job(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, sock = nomad
    out = tmp_path / "targets.json"
    _run_once(poller, sock, out, monkeypatch)
    assert json.loads(out.read_text()) == [
        {
            "targets": ["aaaa0000-0000-0000-0000-000000000001"],
            "labels": {
                "alloc_id": "aaaa0000-0000-0000-0000-000000000001",
                "nomad_job": "invented-web",
            },
        },
        {
            "targets": ["bbbb0000-0000-0000-0000-000000000002"],
            "labels": {
                "alloc_id": "bbbb0000-0000-0000-0000-000000000002",
                "nomad_job": "invented-gate",
            },
        },
    ]


def test_file_is_replaced_by_rename_not_rewritten_in_place(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reader holding the old file must never see it half written."""
    _, sock = nomad
    out = tmp_path / "targets.json"
    out.write_text("[]")
    before = out.stat().st_ino
    _run_once(poller, sock, out, monkeypatch)
    assert out.stat().st_ino != before
    assert not list(tmp_path.glob("targets.json?*")), "a temporary file was left behind"


def test_an_api_error_keeps_the_last_good_file(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, sock = nomad
    out = tmp_path / "targets.json"
    _run_once(poller, sock, out, monkeypatch)
    good = out.read_text()
    state.status, state.body = 403, b"Permission denied"
    with pytest.raises(RuntimeError, match="403"):
        _run_once(poller, sock, out, monkeypatch)
    assert out.read_text() == good


def test_script_holds_nothing_the_jobspec_or_template_would_interpolate() -> None:
    """services.tf pastes the file into a jobspec heredoc rendered by a template."""
    text = SCRIPT.read_text()
    for token in ("${", "%{", "<<<<", ">>>>"):
        assert token not in text, f"{token} would be read by HCL or consul-template"


def test_repeated_errors_end_the_process_so_nomad_restarts_it(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A loop that only logs would hide a revoked token from the task events."""
    state, sock = nomad
    state.status, state.body = 403, b"Permission denied"
    monkeypatch.setattr(poller, "SOCKET", str(sock))
    monkeypatch.setattr(poller, "OUT", str(tmp_path / "targets.json"))
    monkeypatch.setattr(poller, "INTERVAL", 0)
    monkeypatch.setattr(poller, "MAX_FAILURES", 3)
    monkeypatch.setenv("NODE_ID", NODE_ID)
    monkeypatch.setenv("NOMAD_TOKEN", TOKEN)
    monkeypatch.setattr("sys.argv", ["nomad_alloc_targets.py"])
    with pytest.raises(RuntimeError, match="403"):
        poller.main()
    assert len(state.requests) == 3


def test_a_good_poll_resets_the_failure_count(
    poller: ModuleType,
    nomad: tuple[FakeNomad, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, sock = nomad
    state.statuses = [403, 200, 403, 200, 403, 403]
    monkeypatch.setattr(poller, "SOCKET", str(sock))
    monkeypatch.setattr(poller, "OUT", str(tmp_path / "targets.json"))
    monkeypatch.setattr(poller, "INTERVAL", 0)
    monkeypatch.setattr(poller, "MAX_FAILURES", 2)
    monkeypatch.setenv("NODE_ID", NODE_ID)
    monkeypatch.setenv("NOMAD_TOKEN", TOKEN)
    monkeypatch.setattr("sys.argv", ["nomad_alloc_targets.py"])
    with pytest.raises(RuntimeError):
        poller.main()
    assert len(state.requests) == 6, "only the last two failures in a row end it"
