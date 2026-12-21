"""The openobserve-dataset-feeder job: copies OpenViking tool calls into a dataset.

The feed tests run the real script against a local server that answers like
OpenObserve v1.2.0: a telemetry item is posted by span, and posting a span the
dataset holds answers `created: false` (checked live on 2026-12-20).
"""

import base64
import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
APPS = REPO_ROOT / "deployments" / "applications"
JOBSPEC = APPS / "services" / "openobserve-dataset-feeder.hcl"
SCRIPT = APPS / "services" / "openobserve-dataset-feeder" / "feed.py"
DATASET = "viking_search_calls"


class _OpenObserve:
    def __init__(self) -> None:
        self.spans: list[dict[str, Any]] = []
        self.items: dict[str, dict[str, Any]] = {}
        self.refused: set[str] = set()
        self.dropped: set[str] = set()
        self.queries: list[dict[str, Any]] = []
        self.posts = 0
        self.logins: set[str | None] = set()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

            def _answer(self, body: Any, status: int = 200) -> None:
                fake.logins.add(self.headers["authorization"])
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                url = urlsplit(self.path)
                if url.path == "/api/default/datasets/7/items":
                    asked = parse_qs(url.query)
                    assert asked["includeDeleted"] == ["true"]
                    start, size = int(asked["from"][0]), int(asked["size"][0])
                    newest = list(reversed(fake.items))[start : start + size]
                    self._answer({"list": [{"sourceSpanId": span} for span in newest]})
                    return
                assert self.path == "/api/default/datasets"
                self._answer({"list": [{"id": "7", "name": DATASET}]})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if self.path == "/api/default/_search?type=traces":
                    query = body["query"]
                    fake.queries.append(query)
                    start = query["from"]
                    self._answer({"hits": fake.spans[start : start + query["size"]]})
                    return
                assert self.path == "/api/default/datasets/7/items"
                fake.posts += 1
                if body["refId"] in fake.dropped:
                    self.close_connection = True
                    return
                if body["refId"] in fake.refused:
                    self._answer({"message": "no"}, 500)
                    return
                created = body["refId"] not in fake.items
                fake.items.setdefault(body["refId"], body)
                self._answer({"created": created})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def run(self, dataset: str = DATASET) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "OPENOBSERVE_URL": f"http://127.0.0.1:{self.server.server_port}",
            "OPENOBSERVE_USER": "feeder@lab",
            "OPENOBSERVE_TOKEN": "secret-token",
            "DATASET": dataset,
            "LOOKBACK_HOURS": "24",
        }
        return subprocess.run(
            [sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60
        )


@pytest.fixture
def openobserve() -> Iterator[_OpenObserve]:
    fake = _OpenObserve()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


def _span(number: int, tool: str = "viking_search", result: str | None = "found") -> dict[str, Any]:
    span = {
        "span_id": f"s{number}",
        "trace_id": f"t{number}",
        "_timestamp": 1000 + number,
        "gen_ai_tool_name": tool,
        "gen_ai_tool_call_arguments": "{}",
    }
    return span | ({} if result is None else {"gen_ai_tool_call_result": result})


def test_feed_adds_each_call_with_its_tool_and_result(openobserve: _OpenObserve) -> None:
    openobserve.spans = [_span(1), _span(2, "viking_read", None)]
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    first, second = openobserve.items["s1"], openobserve.items["s2"]
    assert (first["entryPoint"], first["refType"]) == ("telemetry", "span")
    assert first["refTraceStartTime"] == 1001
    assert first["tags"] == ["viking_search"]
    assert first["expectedOutput"] == "found"
    assert second["tags"] == ["viking_read"]
    assert "expectedOutput" not in second


def test_feed_reads_past_one_page_and_a_second_run_adds_nothing(openobserve: _OpenObserve) -> None:
    openobserve.spans = [_span(n) for n in range(120)]
    assert "120 added" in openobserve.run().stdout
    assert "120 calls, 0 added, 0 failed" in openobserve.run().stdout
    assert len(openobserve.items) == 120
    assert openobserve.posts == 120, "a call the dataset holds is not sent again"


def test_feed_one_refused_or_dropped_call_fails_the_run_after_the_others(
    openobserve: _OpenObserve,
) -> None:
    openobserve.spans = [_span(1), _span(2), _span(3)]
    for refused, dropped in (({"s2"}, set()), (set(), {"s2"})):
        openobserve.items, openobserve.refused, openobserve.dropped = {}, refused, dropped
        result = openobserve.run()
        assert result.returncode == 1
        assert "s2" in result.stderr
        assert set(openobserve.items) == {"s1", "s3"}


def test_feed_counts_calls_without_arguments_and_does_not_send_them(
    openobserve: _OpenObserve,
) -> None:
    missing = {k: v for k, v in _span(2).items() if k != "gen_ai_tool_call_arguments"}
    openobserve.spans = [_span(1), missing, _span(3) | {"gen_ai_tool_call_arguments": ""}]
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    assert "3 calls, 1 added, 0 failed, 2 without arguments" in result.stdout
    assert set(openobserve.items) == {"s1"}


def test_feed_asks_for_every_openviking_tool_in_the_window(openobserve: _OpenObserve) -> None:
    openobserve.run()
    [query] = openobserve.queries
    assert "LIKE '%viking%'" in query["sql"]
    assert query["end_time"] - query["start_time"] == 24 * 3_600_000_000


def test_feed_fails_on_an_unknown_dataset_and_keeps_the_token_out_of_its_output(
    openobserve: _OpenObserve,
) -> None:
    result = openobserve.run(dataset="other")
    assert result.returncode != 0
    assert "other" in result.stderr
    assert "secret-token" not in result.stdout + result.stderr
    assert openobserve.logins == {"Basic " + base64.b64encode(b"feeder@lab:secret-token").decode()}


def test_job_script_holds_nothing_nomad_would_expand() -> None:
    script = SCRIPT.read_text()
    assert not [mark for mark in ("${", "%{", "{{") if mark in script]


def test_job_runs_every_quarter_and_looks_back_further() -> None:
    jobspec = JOBSPEC.read_text()
    assert re.search(r'crons\s*=\s*\["\*/15 \* \* \* \*"\]', jobspec)
    assert re.search(r"prohibit_overlap\s*=\s*true", jobspec)
    assert re.search(r'LOOKBACK_HOURS\s*=\s*"168"', jobspec)


def test_job_dataset_is_the_one_in_git() -> None:
    services = (APPS / "services.tf").read_text()
    name = re.search(r'openviking_calls_dataset = "(\w+)"', services)
    assert name
    file = APPS / "openobserve" / "evals" / "datasets" / f"{name[1]}.json"
    assert json.loads(file.read_text())["name"] == name[1] == DATASET


# ---- the login script, against stand-ins for vault, ssh, curl and sleep ----

ACCOUNT = "feeder@lab"
LOGIN_SCRIPT = REPO_ROOT / "scripts" / "openobserve_mint_service_login.sh"
_STUB = """#!__PYTHON__
import json, os, sys
from pathlib import Path
from urllib.parse import urlsplit

name, args = Path(sys.argv[0]).name, sys.argv[1:]
path = Path(os.environ["STUB_STATE"])
state = json.loads(path.read_text())
state["argv"].append([name, *args])
out, code = "", 0
if name == "vault" and args[1] == "get":
    if "default/openobserve/root" in args:
        out = "root@lab" if "-field=email" in args else "Root-Pass"
    else:
        out = state["vault"]["token"]
elif name == "vault":
    for pair in args:
        key, _, value = pair.partition("=")
        if key in ("user", "token"):
            state["vault"][key] = sys.stdin.read() if value == "-" else value
elif name == "curl":
    url = urlsplit(next(a for a in args if a.startswith("http")))
    method = args[args.index("-X") + 1] if "-X" in args else "GET"
    if url.path != "/healthz" and "Root-Pass" not in sys.stdin.read():
        code = 22
    leaf = url.path.removeprefix("/api/default/")
    if leaf == "datasets":
        out = {"list": [{"id": "7", "name": "calls"}]}
    elif leaf == "service_accounts" and method == "GET":
        out = {"data": [{"email": e} for e in state["accounts"]]}
    elif leaf == "service_accounts":
        state["accounts"].append("feeder@lab")
        out = {"token": "Token-at-creation"}
    elif leaf == "service_accounts/feeder@lab":
        state["rotations"] += 1
        out = {"token": f"Token-{state['rotations']}"}
    elif leaf == "roles" and method == "GET":
        code = 22 if state["roles_down"] else 0
        out = state["roles"]
    elif leaf == "roles":
        state["roles"].append("dataset_feeder")
    elif leaf == "roles/dataset_feeder":
        body = args[args.index("--data") + 1].removeprefix("@")
        state["grant"] = json.loads(Path(body).read_text())
path.write_text(json.dumps(state))
if code == 0:
    sys.stdout.write(out if isinstance(out, str) else json.dumps(out))
sys.exit(code)
"""


class _Login:
    def __init__(self, tmp_path: Path) -> None:
        self.path = tmp_path / "state.json"
        self.bin = tmp_path / "bin"
        self.bin.mkdir()
        for command in ("vault", "ssh", "curl", "sleep"):
            (self.bin / command).write_text(_STUB.replace("__PYTHON__", sys.executable))
            (self.bin / command).chmod(0o755)
        self.state: dict[str, Any] = {
            "argv": [],
            "vault": {"user": "unset", "token": "unset"},
            "accounts": [],
            "roles": [],
            "roles_down": False,
            "rotations": 0,
        }

    def run(self) -> int:
        self.path.write_text(json.dumps(self.state))
        result = subprocess.run(
            ["bash", str(LOGIN_SCRIPT), "node", "/no/key", "secret", "default/openobserve/root"]
            + ["default/feeder/login", ACCOUNT, "dataset_feeder", "dataset:_all_default=AllowList"]
            + ["traces:default=AllowGet", "dataset:@calls=AllowGet", "dataset:@calls=AllowPut"],
            env={
                **os.environ,
                "PATH": f"{self.bin}:{os.environ['PATH']}",
                "STUB_STATE": str(self.path),
            },
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.state = json.loads(self.path.read_text())
        shown = json.dumps(self.state["argv"]) + result.stdout + result.stderr
        assert "Root-Pass" not in shown and "Token-" not in shown
        return result.returncode


@pytest.fixture
def login(tmp_path: Path) -> _Login:
    return _Login(tmp_path)


def test_login_is_made_once_and_then_kept(login: _Login) -> None:
    for _ in range(2):
        assert login.run() == 0
        assert login.state["vault"] == {"user": ACCOUNT, "token": "Token-1"}
    assert login.state["accounts"] == [ACCOUNT]


def test_login_may_write_only_the_one_dataset(login: _Login) -> None:
    assert login.run() == 0
    grant = login.state["grant"]
    assert grant["add_users"] == [ACCOUNT]
    assert {(g["object"], g["permission"]) for g in grant["add"]} == {
        ("dataset:_all_default", "AllowList"),
        ("traces:default", "AllowGet"),
        ("dataset:7", "AllowGet"),
        ("dataset:7", "AllowPut"),
    }


def test_login_recovers_when_a_run_fails_after_making_the_account(login: _Login) -> None:
    login.state["vault"] = {"user": ACCOUNT, "token": "stale-from-a-wiped-volume"}
    login.state["roles_down"] = True
    assert login.run() != 0
    assert login.state["accounts"] == [ACCOUNT]
    login.state["roles_down"] = False
    assert login.run() == 0
    assert login.state["vault"]["token"] == "Token-1"
