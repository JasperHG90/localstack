"""OpenObserve counts the tool calls in Bifrost's chat spans, with a scheduled SQL pipeline.

Loop tickets `openobserve-tool-calls` and `openobserve-tool-calls-sql`.
OpenObserve v1.2.0's Session view and Tool Hotspots count only spans whose
`gen_ai_operation_name` is `execute_tool`, and nothing in the cluster sends one
(spike:openobserve-tool-calls/1). A scheduled pipeline runs
`gen_ai/tool_calls.sql` over each minute of the `default` traces stream, 10
minutes late, and writes one `execute_tool` row per tool call in a chat span's
reply back into `default`. `scripts/openobserve_push_genai_settings.sh` puts
the SQL into the pipeline and pushes it, and on its first run replaces the
realtime pipeline and the 8 `tool_call_<i>` functions that came before
(spike:openobserve-tool-calls-sql/3, /4).

The `docker` tests run the files from git on a local OpenObserve at the
production digest with invented spans. They are left out of the default run:
`uv run pytest -m docker -k local`.
"""

import base64
import json
import re
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from tests.test_openobserve_agent_mapping import (
    APPS,
    ROOT_PASSWORD,
    TOOL_CALLS_PIPELINE,
    TOOL_CALLS_SQL,
    _block,
    _Fake,
    _push_resource,
)

FUNCTIONS_API = "/api/default/functions"
PIPELINES_API = "/api/default/pipelines"
TRACES = {
    "node_type": "stream",
    "org_id": "default",
    "stream_name": "default",
    "stream_type": "traces",
}


def _pipeline() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(TOOL_CALLS_PIPELINE.read_text())
    return loaded


def _sent() -> dict[str, Any]:
    """The pipeline as the push sends it: the file with the SQL in its query node."""
    pipeline = _pipeline()
    for node in pipeline["nodes"]:
        if node["data"]["node_type"] == "query":
            node["data"]["query_condition"]["sql"] = TOOL_CALLS_SQL.read_text()
    return pipeline


def _query_node(pipeline: dict[str, Any]) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = [
        n for n in pipeline["nodes"] if n["data"]["node_type"] == "query"
    ]
    [node] = nodes
    return node


# ---- the pipeline file ----


def test_pipeline_file_is_one_scheduled_query_into_the_default_traces_stream() -> None:
    pipeline = _pipeline()
    assert pipeline["name"] == "tool_calls"
    assert pipeline["source"] == {"source_type": "scheduled"}
    [source] = [n for n in pipeline["nodes"] if n["io_type"] == "input"]
    [sink] = [n for n in pipeline["nodes"] if n["io_type"] == "output"]
    assert len(pipeline["nodes"]) == 2
    assert sink["data"] == TRACES
    data = source["data"]
    assert (data["node_type"], data["org_id"], data["stream_type"]) == (
        "query",
        "default",
        "traces",
    )
    assert [(e["source"], e["target"]) for e in pipeline["edges"]] == [(source["id"], sink["id"])]


def test_pipeline_file_runs_every_minute_over_one_minute_ten_minutes_late() -> None:
    data = _query_node(_pipeline())["data"]
    trigger = data["trigger_condition"]
    assert (trigger["period"], trigger["frequency"], trigger["frequency_type"]) == (
        1,
        1,
        "minutes",
    )
    assert trigger["cron"] == ""
    assert data["delay"] == 10
    assert "start_at" not in data, "the push sets start_at when it creates the pipeline"


def test_pipeline_file_carries_no_sql_of_its_own() -> None:
    assert _query_node(_pipeline())["data"]["query_condition"] == {"type": "sql"}
    assert "SELECT" not in TOOL_CALLS_PIPELINE.read_text().upper()


# ---- the SQL file ----


def _sql_code() -> str:
    return "\n".join(line.split("--", 1)[0] for line in TOOL_CALLS_SQL.read_text().splitlines())


def _selected() -> dict[str, str]:
    """The final SELECT's output columns, by alias, with their expressions."""
    code = _sql_code()
    final = code[code.rindex("\nSELECT ") + len("\nSELECT ") : code.rindex("\nFROM ")]
    columns: dict[str, str] = {}
    depth, start = 0, 0
    for i, char in enumerate(final + ","):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and depth == 0:
            item = " ".join(final[start:i].split())
            match = re.fullmatch(r"(.+?)\s+AS\s+(\w+)", item)
            alias = match.group(2) if match else item
            columns[alias] = match.group(1) if match else item
            start = i + 1
    return columns


def test_sql_file_reads_chat_spans_of_the_default_stream_only() -> None:
    code = _sql_code()
    assert 'FROM "default"' in code
    assert "gen_ai_operation_name = 'chat'" in code
    assert "gen_ai_output_messages" in code
    assert "input_messages" not in code


def test_sql_file_selects_an_execute_tool_row_on_the_chat_span() -> None:
    columns = _selected()
    assert columns["gen_ai_operation_name"] == "'execute_tool'"
    assert columns["reference_parent_span_id"] == "span_id"
    assert "'tool'" in columns["gen_ai_tool_name"]
    assert "'id'" in columns["gen_ai_tool_call_id"]
    assert "row_number()" in columns["span_id"]
    for kept in ("_timestamp", "trace_id", "gen_ai_conversation_id", "gen_ai_agent_name"):
        assert columns[kept] == kept


def test_sql_file_row_carries_no_tokens_cost_model_or_messages() -> None:
    columns = _selected()
    for name in columns:
        assert not name.startswith("gen_ai_usage"), name
        assert "model" not in name, name
        assert "messages" not in name, name


# ---- the Terraform that runs the push ----


def test_terraform_passes_the_sql_and_the_pipeline_to_the_push() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert provisioner.index("openobserve/gen_ai/tool_calls.sql") < provisioner.index(
        "openobserve/gen_ai/tool_calls_pipeline.json"
    )
    assert ".vrl" not in provisioner
    assert not (APPS / "openobserve" / "gen_ai" / "tool_call.vrl").exists()
    assert re.findall(r"^\s*triggers_replace\s*=\s*(.+?)\s*$", _push_resource(), re.M) == [
        "timestamp()"
    ]
    depends = re.search(r"depends_on\s*=\s*\[([^\]]*)\]", _push_resource())
    assert depends and "nomad_job.openobserve" in depends.group(1)


# ---- the push script, against a fake OpenObserve ----


@pytest.fixture
def fake(tmp_path: Path) -> _Fake:
    return _Fake(tmp_path)


def _writes(fake: _Fake) -> list[dict[str, Any]]:
    path = fake.state / "requests.jsonl"
    lines = path.read_text().splitlines() if path.exists() else []
    return [
        r
        for r in map(json.loads, lines)
        if r["method"] != "GET" and r["path"].startswith((FUNCTIONS_API, PIPELINES_API))
    ]


def _all_pushed(fake: _Fake) -> None:
    result = fake.run()
    assert result.returncode == 0, result.stderr


def _old_functions() -> list[dict[str, Any]]:
    return [
        {"name": f"tool_call_{i}", "function": f"index = {i}\n.", "params": "row", "transType": 0}
        for i in range(8)
    ]


def _old_pipeline() -> dict[str, Any]:
    """The realtime pipeline the scheduled one replaces, as GET returned it."""
    functions = [
        {
            "id": f"tool-call-{i}",
            "io_type": "default",
            "position": {"x": 300.0, "y": 240.0},
            "data": {"node_type": "function", "name": f"tool_call_{i}", "after_flatten": True},
        }
        for i in range(8)
    ]
    ends = [
        {"id": "in", "io_type": "input", "position": {"x": 0.0, "y": 0.0}, "data": TRACES},
        {"id": "out", "io_type": "output", "position": {"x": 0.0, "y": 480.0}, "data": TRACES},
    ]
    return {
        "pipeline_id": "pl-old",
        "version": 3,
        "enabled": True,
        "org": "default",
        "name": "tool_calls",
        "description": "the realtime one",
        "source": {
            "source_type": "realtime",
            "org_id": "default",
            "stream_name": "default",
            "stream_type": "traces",
        },
        "nodes": ends + functions,
        "edges": [],
    }


def test_push_replaces_the_realtime_pipeline_and_its_functions_in_order(fake: _Fake) -> None:
    fake.seed_functions(
        [*_old_functions(), {"name": "keep_me", "function": ".", "params": "row", "transType": 0}]
    )
    fake.seed_pipelines([_old_pipeline()])
    before = time.time()
    _all_pushed(fake)
    after = time.time()
    writes = _writes(fake)
    assert [(w["method"], w["path"]) for w in writes] == [
        ("DELETE", f"{PIPELINES_API}/pl-old"),
        *[("DELETE", f"{FUNCTIONS_API}/tool_call_{i}") for i in range(8)],
        ("POST", PIPELINES_API),
    ]
    posted = writes[-1]["body"]
    start_at = _query_node(posted)["data"].pop("start_at")
    assert int(before) * 1_000_000 <= start_at <= int(after + 1) * 1_000_000
    assert posted == _sent()
    assert [f["name"] for f in fake.stored("functions")] == ["keep_me"]
    [stored] = fake.stored("pipelines")
    assert stored["source"]["source_type"] == "scheduled"


def test_push_creates_the_pipeline_with_a_start_on_a_fresh_org(fake: _Fake) -> None:
    _all_pushed(fake)
    [write] = _writes(fake)
    assert (write["method"], write["path"]) == ("POST", PIPELINES_API)
    data = _query_node(write["body"])["data"]
    assert data["query_condition"]["sql"] == TOOL_CALLS_SQL.read_text()
    assert isinstance(data["start_at"], int)


def test_push_writes_nothing_when_everything_matches(fake: _Fake) -> None:
    _all_pushed(fake)
    _all_pushed(fake)
    assert not _writes(fake)


def test_push_updates_a_pipeline_that_differs_with_its_id_and_version(fake: _Fake) -> None:
    _all_pushed(fake)
    [stored] = fake.stored("pipelines")
    _query_node(stored)["data"]["query_condition"]["sql"] = "SELECT 1"
    stored["version"] = 4
    fake.seed_pipelines([stored])
    _all_pushed(fake)
    [write] = _writes(fake)
    assert (write["method"], write["path"]) == ("PUT", PIPELINES_API)
    assert write["body"] == {**_sent(), "pipeline_id": stored["pipeline_id"], "version": 4}


def test_push_fails_when_two_pipelines_share_the_name(fake: _Fake) -> None:
    _all_pushed(fake)
    [stored] = fake.stored("pipelines")
    fake.seed_pipelines([stored, {**stored, "pipeline_id": "pl-twin"}])
    result = fake.run()
    assert result.returncode != 0
    assert "more than one pipeline is named tool_calls" in result.stderr
    assert not _writes(fake)


def test_push_keeps_the_root_password_off_command_lines_and_output(fake: _Fake) -> None:
    fake.seed_functions(_old_functions())
    fake.seed_pipelines([_old_pipeline()])
    result = fake.run()
    assert result.returncode == 0, result.stderr
    assert _writes(fake)
    argv = (fake.state / "argv.jsonl").read_text()
    assert ROOT_PASSWORD not in argv
    assert ROOT_PASSWORD not in result.stdout
    assert ROOT_PASSWORD not in result.stderr


# ---- the files from git on a local OpenObserve ----

IMAGE = re.search(
    r'image\s*=\s*"(public\.ecr\.aws/zinclabs/openobserve-enterprise@sha256:[0-9a-f]{64})"',
    (APPS / "services" / "openobserve.hcl").read_text(),
)
LOCAL_ROOT = ("root@example.com", "Invented-Pass#123")


class _Local:
    """A throwaway OpenObserve container, reached on a random local port."""

    def __init__(self) -> None:
        assert IMAGE, "no openobserve-enterprise digest in services/openobserve.hcl"
        self.name = f"o2-tool-calls-{secrets.token_hex(4)}"
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                self.name,
                "-p",
                "127.0.0.1::5080",
                "-e",
                f"ZO_ROOT_USER_EMAIL={LOCAL_ROOT[0]}",
                "-e",
                f"ZO_ROOT_USER_PASSWORD={LOCAL_ROOT[1]}",
                "-e",
                "ZO_DATA_DIR=/data",
                "-e",
                "ZO_TELEMETRY=false",
                IMAGE.group(1),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        port = (
            subprocess.run(
                ["docker", "port", self.name, "5080"], check=True, capture_output=True, text=True
            )
            .stdout.split(":")[-1]
            .strip()
        )
        self.base = f"http://127.0.0.1:{port}"
        for _ in range(120):
            try:
                with urllib.request.urlopen(self.base + "/healthz", timeout=2):
                    return
            except (urllib.error.URLError, ConnectionError):
                time.sleep(1)
        pytest.fail("local openobserve did not start")

    def call(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        req = urllib.request.Request(self.base + path, method=method)
        auth = base64.b64encode(f"{LOCAL_ROOT[0]}:{LOCAL_ROOT[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {auth}")
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, data=data, timeout=30) as reply:
                return reply.status, json.loads(reply.read() or b"null")
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()

    def stop(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)


def _attr(key: str, value: Any) -> dict[str, Any]:
    kind = "intValue" if isinstance(value, int) else "stringValue"
    return {"key": key, "value": {kind: str(value)}}


def _span(trace: str, span: str, start: int, attrs: dict[str, Any]) -> dict[str, Any]:
    return {
        "traceId": trace,
        "spanId": span,
        "parentSpanId": "",
        "name": "chat invented-model",
        "kind": 3,
        "startTimeUnixNano": str(start),
        "endTimeUnixNano": str(start + 800_000_000),
        "attributes": [_attr(k, v) for k, v in attrs.items()],
        "status": {},
    }


def _reply(calls: list[tuple[str | None, str | None]]) -> str:
    """Bifrost's output messages; a None id or name leaves that key out."""
    tool_calls = [
        {k: v for k, v in (("id", ident), ("name", name)) if v is not None}
        | {"type": "function", "args": json.dumps({"query": "invented"})}
        for ident, name in calls
    ]
    return json.dumps([{"role": "assistant", "content": "", "tool_calls": tool_calls}])


def _chat(session: str, calls: list[tuple[str | None, str | None]]) -> dict[str, Any]:
    """A chat span's attributes. Without a request model OpenObserve drops the messages."""
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.request.model": "invented-model",
        "gen_ai.output.messages": _reply(calls),
        "gen_ai.input.messages": json.dumps(
            [
                {"role": "user", "content": "an invented question"},
                json.loads(_reply([("x", "y")]))[0],
            ]
        ),
        "gen_ai.usage.input_tokens": 5,
        "gen_ai.usage.output_tokens": 5,
        "traceloop.association.properties.session_id": session,
        "bifrost.virtual_key.name": "invented-agent",
    }


def _sub(want: Any, have: Any) -> bool:
    """The push's check: every field the file sets is stored with the same value."""
    if isinstance(want, dict):
        return isinstance(have, dict) and all(
            k in have and _sub(v, have[k]) for k, v in want.items()
        )
    if isinstance(want, list):
        return (
            isinstance(have, list)
            and len(want) == len(have)
            and all(_sub(w, h) for w, h in zip(want, have, strict=True))
        )
    return bool(want == have)


@pytest.mark.docker
def test_local_openobserve_runs_the_sql_and_keeps_the_pipeline_as_sent() -> None:
    if not shutil.which("docker"):
        pytest.fail("this test needs docker")
    o2 = _Local()
    try:
        status, _ = o2.call(
            "PUT",
            "/api/default/settings/gen_ai/agent_mapping",
            json.loads((APPS / "openobserve" / "gen_ai" / "agent_mapping.json").read_text()),
        )
        assert status == 200
        session = f"s-invented-{secrets.token_hex(4)}"
        now = time.time_ns()
        calls: list[list[tuple[str | None, str | None]]] = [
            [("call_inv_1", "viking_search"), ("call_inv_2", "viking_read")],
            [],
            [(f"call_inv_m{k}", f"invented_tool_{k}") for k in range(10)],
            [(None, None), (None, None), ("call_inv_3", "")],
        ]
        traces = [secrets.token_hex(16) for _ in calls]
        chats = [secrets.token_hex(8) for _ in calls]
        spans = [
            _span(trace, chat, now + n * 1_000_000_000, _chat(session, c))
            for n, (trace, chat, c) in enumerate(zip(traces, chats, calls, strict=True))
        ]
        resource = {"attributes": [_attr("service.name", "bifrost")]}
        body = {
            "resourceSpans": [
                {
                    "resource": resource,
                    "scopeSpans": [{"scope": {"name": "bifrost"}, "spans": spans}],
                }
            ]
        }
        assert o2.call("POST", "/api/default/v1/traces", body)[0] == 200

        window = {"start_time": now // 1000 - 600_000_000, "end_time": now // 1000 + 600_000_000}
        query = {"sql": TOOL_CALLS_SQL.read_text(), **window, "from": 0, "size": 500}
        rows: list[dict[str, Any]] = []
        for _ in range(30):
            status, reply = o2.call("POST", "/api/default/_search?type=traces", {"query": query})
            assert status == 200, reply
            rows = reply["hits"]
            if len(rows) == 15:
                break
            time.sleep(1)
        per_trace = [[r for r in rows if r["trace_id"] == t] for t in traces]
        assert [len(p) for p in per_trace] == [2, 0, 10, 3]
        assert sorted(r["gen_ai_tool_name"] for r in per_trace[0]) == [
            "viking_read",
            "viking_search",
        ]
        assert sorted(r["gen_ai_tool_call_id"] for r in per_trace[2]) == sorted(
            f"call_inv_m{k}" for k in range(10)
        )
        assert [r["gen_ai_tool_name"] for r in per_trace[3]] == ["tool"] * 3
        assert sorted(r["gen_ai_tool_call_id"] for r in per_trace[3]) == ["", "", "call_inv_3"]
        for trace_rows, chat in zip(per_trace, chats, strict=True):
            assert {r["reference_parent_span_id"] for r in trace_rows} <= {chat}
        assert {r["gen_ai_operation_name"] for r in rows} == {"execute_tool"}
        assert {r["operation_name"] for r in per_trace[3]} == {"execute_tool tool"}
        assert {r["gen_ai_conversation_id"] for r in rows} == {session}
        assert {r["gen_ai_agent_name"] for r in rows} == {"invented-agent"}
        assert len({r["span_id"] for r in rows} | set(chats)) == len(rows) + len(chats)

        sent = _sent()
        _query_node(sent)["data"]["start_at"] = now // 1000
        status, reply = o2.call("POST", PIPELINES_API, sent)
        assert status == 200, reply
        status, reply = o2.call("GET", PIPELINES_API)
        assert status == 200, reply
        [stored] = [p for p in reply["list"] if p["name"] == "tool_calls"]
        assert stored["enabled"] is True
        assert _sub(_sent(), stored), "the push would PUT this pipeline on every apply"
    finally:
        o2.stop()
