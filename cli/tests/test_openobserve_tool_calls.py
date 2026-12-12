"""OpenObserve counts the tool calls in Bifrost's chat spans, through an ingest pipeline from git.

Loop ticket `openobserve-tool-calls`. OpenObserve v1.2.0's Session view and
Tool Hotspots count only spans whose `gen_ai_operation_name` is `execute_tool`,
and nothing in the cluster sends one (spike:openobserve-tool-calls/1). A
realtime pipeline on the `default` traces stream keeps every span and adds one
`execute_tool` row per tool call in a chat span's output messages. A VRL
function cannot fan one record out there, so the pipeline sends each chat span
down 8 branches and function i turns call i into a row
(spike:openobserve-tool-calls/2). `scripts/openobserve_push_genai_settings.sh`
pushes the function and the pipeline from git.

The `docker` tests run the files from git on a local OpenObserve at the
production digest with invented spans; one also checks that a call with no
name is named `tool` and calls with no id get their own span ids (loop ticket
`openobserve-tool-calls-reviewer-f1`). They are left out of the default run:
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
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from tests.test_openobserve_agent_mapping import (
    APPS,
    ROOT_PASSWORD,
    TOOL_CALL_VRL,
    TOOL_CALLS_PIPELINE,
    _block,
    _Fake,
    _push_resource,
)

BRANCHES = 8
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


def _function(index: int) -> str:
    return TOOL_CALL_VRL.read_text().replace("__INDEX__", str(index))


# ---- the pipeline file ----


def _nodes() -> dict[str, dict[str, Any]]:
    return {n["id"]: n for n in _pipeline()["nodes"]}


def _edges() -> set[tuple[str, str]]:
    return {(e["source"], e["target"]) for e in _pipeline()["edges"]}


def _condition(node: dict[str, Any]) -> tuple[str, str, str]:
    data = node["data"]
    assert data["node_type"] == "condition"
    assert data["version"] == 2
    [rule] = data["conditions"]["conditions"]
    assert rule["filterType"] == "condition"
    return rule["column"], rule["operator"], rule["value"]


def test_pipeline_file_is_one_realtime_pipeline_on_the_default_traces_stream() -> None:
    pipeline = _pipeline()
    assert pipeline["name"] == "tool_calls"
    assert pipeline["source"] == {"source_type": "realtime"}
    ends = [n for n in pipeline["nodes"] if n["io_type"] in ("input", "output")]
    assert sorted(n["io_type"] for n in ends) == ["input", "output"]
    assert all(n["data"] == TRACES for n in ends)


def test_pipeline_file_keeps_every_span_through_a_direct_edge() -> None:
    nodes = _nodes()
    [source] = [i for i, n in nodes.items() if n["io_type"] == "input"]
    [sink] = [i for i, n in nodes.items() if n["io_type"] == "output"]
    assert (source, sink) in _edges()


def test_pipeline_file_routes_chat_spans_with_tool_calls_through_eight_functions() -> None:
    nodes = _nodes()
    [source] = [i for i, n in nodes.items() if n["io_type"] == "input"]
    [sink] = [i for i, n in nodes.items() if n["io_type"] == "output"]
    conditions = {
        i: _condition(n) for i, n in nodes.items() if n["data"]["node_type"] == "condition"
    }
    [before] = [
        i
        for i, c in conditions.items()
        if c == ("gen_ai_output_messages", "contains", "tool_calls")
    ]
    [after] = [
        i for i, c in conditions.items() if c == ("gen_ai_operation_name", "=", "execute_tool")
    ]
    functions = {i: n["data"] for i, n in nodes.items() if n["data"]["node_type"] == "function"}
    assert sorted(f["name"] for f in functions.values()) == sorted(
        f"tool_call_{i}" for i in range(BRANCHES)
    )
    assert all(f["after_flatten"] is True for f in functions.values())
    want = {(source, sink), (source, before), (after, sink)}
    for ident in functions:
        want |= {(before, ident), (ident, after)}
    assert _edges() == want
    assert set(nodes) == {source, sink, before, after, *functions}
    assert len(_pipeline()["edges"]) == len(want), "an edge is listed twice"


# ---- the VRL function ----


def _row_literal() -> str:
    match = re.search(r"^\s*\. = \{(.*?)^\s*\}", TOOL_CALL_VRL.read_text(), re.M | re.S)
    assert match, "the function builds no row"
    return match.group(1)


def test_vrl_holds_the_index_placeholder_once() -> None:
    text = TOOL_CALL_VRL.read_text()
    assert text.count("__INDEX__") == 1
    assert "index = __INDEX__" in text
    assert "get(calls, [index])" in text


def test_vrl_reads_the_calls_from_the_reply_only() -> None:
    code = "\n".join(
        line for line in TOOL_CALL_VRL.read_text().splitlines() if not line.lstrip().startswith("#")
    )
    assert ".gen_ai_output_messages" in code
    assert "input_messages" not in code


def test_vrl_builds_an_execute_tool_row_on_the_chat_span() -> None:
    row = _row_literal()
    fields = dict(re.findall(r'"(\w+)":\s*(.+?),?\s*$', row, re.M))
    assert fields["gen_ai_operation_name"] == '"execute_tool"'
    assert fields["gen_ai_tool_name"] == "name"
    assert fields["gen_ai_tool_call_id"] == "id"
    assert fields["reference_parent_span_id"] == ".span_id"
    assert fields["trace_id"] == ".trace_id"
    assert fields["gen_ai_conversation_id"] == ".gen_ai_conversation_id"
    assert fields["gen_ai_agent_name"] == ".gen_ai_agent_name"


def test_vrl_row_carries_no_tokens_cost_model_or_messages() -> None:
    row = _row_literal()
    for key in (
        "gen_ai_usage",
        "gen_ai_request_model",
        "gen_ai_response_model",
        "gen_ai_input_messages",
        "gen_ai_output_messages",
    ):
        assert key not in row, key


# ---- the Terraform that runs the push ----


def test_terraform_passes_the_function_and_the_pipeline_to_the_push() -> None:
    provisioner = _block(_push_resource(), r'^\s*provisioner "local-exec"')
    assert "openobserve/gen_ai/tool_call.vrl" in provisioner
    assert "openobserve/gen_ai/tool_calls_pipeline.json" in provisioner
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


def test_push_creates_the_functions_then_the_pipeline_on_a_fresh_org(fake: _Fake) -> None:
    _all_pushed(fake)
    writes = _writes(fake)
    assert [(w["method"], w["path"]) for w in writes] == [
        *[("POST", FUNCTIONS_API)] * BRANCHES,
        ("POST", PIPELINES_API),
    ]
    for index, write in enumerate(writes[:BRANCHES]):
        assert write["body"] == {
            "name": f"tool_call_{index}",
            "function": _function(index),
            "params": "row",
            "transType": 0,
        }
    assert writes[-1]["body"] == _pipeline()


def test_push_writes_nothing_when_everything_matches(fake: _Fake) -> None:
    _all_pushed(fake)
    _all_pushed(fake)
    assert not _writes(fake)


def test_push_updates_a_function_whose_text_differs(fake: _Fake) -> None:
    _all_pushed(fake)
    functions = fake.stored("functions")
    functions[3]["function"] = ".edited_in_the_ui = true\n."
    fake.seed_functions(functions)
    _all_pushed(fake)
    [write] = _writes(fake)
    assert (write["method"], write["path"]) == ("PUT", f"{FUNCTIONS_API}/tool_call_3")
    assert write["body"]["function"] == _function(3)


def test_push_updates_a_pipeline_that_differs_with_its_id_and_version(fake: _Fake) -> None:
    _all_pushed(fake)
    [stored] = fake.stored("pipelines")
    stored["edges"] = stored["edges"][1:]
    stored["version"] = 4
    fake.seed_pipelines([stored])
    _all_pushed(fake)
    [write] = _writes(fake)
    assert (write["method"], write["path"]) == ("PUT", PIPELINES_API)
    assert write["body"] == {**_pipeline(), "pipeline_id": stored["pipeline_id"], "version": 4}


def test_push_keeps_the_root_password_off_command_lines_and_output(fake: _Fake) -> None:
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


def _span(
    trace: str, span: str, parent: str, name: str, kind: int, start: int, attrs: dict[str, Any]
) -> dict[str, Any]:
    return {
        "traceId": trace,
        "spanId": span,
        "parentSpanId": parent,
        "name": name,
        "kind": kind,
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


def _chat(session: str, calls: list[tuple[str | None, str | None]], tokens: int) -> dict[str, Any]:
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.request.model": "invented-model",
        "gen_ai.output.messages": _reply(calls),
        "gen_ai.input.messages": json.dumps([{"role": "user", "content": "an invented question"}]),
        "gen_ai.usage.input_tokens": tokens,
        "gen_ai.usage.output_tokens": tokens,
        "gen_ai.usage.total_tokens": 2 * tokens,
        "traceloop.association.properties.session_id": session,
        "bifrost.virtual_key.name": "invented-agent",
    }


@pytest.mark.docker
def test_local_openobserve_counts_one_row_per_tool_call() -> None:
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
        for node in _pipeline()["nodes"]:
            if node["data"]["node_type"] == "function":
                name = node["data"]["name"]
                body = {
                    "name": name,
                    "function": _function(int(name.rsplit("_", 1)[1])),
                    "params": "row",
                    "transType": 0,
                }
                assert o2.call("POST", FUNCTIONS_API, body)[0] == 200
        status, reply = o2.call("POST", PIPELINES_API, _pipeline())
        assert status == 200, reply
        time.sleep(6)  # a new pipeline reaches the ingest cache a few seconds later

        session = f"s-invented-{secrets.token_hex(4)}"
        now = time.time_ns()
        traces = [secrets.token_hex(16) for _ in range(3)]
        roots = [secrets.token_hex(8) for _ in range(3)]
        chats = [secrets.token_hex(8) for _ in range(3)]
        calls: list[list[tuple[str | None, str | None]]] = [
            [("call_inv_1", "viking_search"), ("call_inv_2", "viking_read")],
            [],
            [(f"call_inv_m{k}", f"invented_tool_{k}") for k in range(BRANCHES + 2)],
        ]
        spans = []
        for n, (trace, root, chat) in enumerate(zip(traces, roots, chats, strict=True)):
            start = now + n * 2_000_000_000
            spans.append(
                _span(trace, root, "", "/v1/chat/completions", 2, start, {"http.method": "POST"})
            )
            spans.append(
                _span(
                    trace,
                    chat,
                    root,
                    "chat invented-model",
                    3,
                    start + 10_000_000,
                    _chat(session, calls[n], 5 + n),
                )
            )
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
        time.sleep(15)

        window = {"start_time": now // 1000 - 600_000_000, "end_time": now // 1000 + 600_000_000}
        listed = ", ".join(f"'{t}'" for t in traces)
        status, reply = o2.call(
            "POST",
            "/api/default/_search?type=traces",
            {
                "query": {
                    "sql": f'SELECT * FROM "default" WHERE trace_id IN ({listed})',
                    **window,
                    "from": 0,
                    "size": 500,
                }
            },
        )
        assert status == 200, reply
        rows = reply["hits"]
        tools = [r for r in rows if r.get("gen_ai_operation_name") == "execute_tool"]
        per_trace = [[r for r in tools if r["trace_id"] == t] for t in traces]
        assert [len(p) for p in per_trace] == [2, 0, BRANCHES]
        assert sorted(r["gen_ai_tool_name"] for r in per_trace[0]) == [
            "viking_read",
            "viking_search",
        ]
        for trace_rows, chat in ((per_trace[0], chats[0]), (per_trace[2], chats[2])):
            assert {r["reference_parent_span_id"] for r in trace_rows} == {chat}
        assert {r["gen_ai_conversation_id"] for r in tools} == {session}
        assert {r["gen_ai_agent_name"] for r in tools} == {"invented-agent"}
        kept = [r["span_id"] for r in rows if r.get("gen_ai_operation_name") != "execute_tool"]
        assert sorted(kept) == sorted(roots + chats)
        assert sum(int(r.get("gen_ai_usage_total_tokens") or 0) for r in rows) == 2 * (5 + 6 + 7)

        query = urllib.parse.urlencode(
            {**window, "from": 0, "size": 25, "sort_by": "end_time", "sort_order": "desc"}
        )
        status, reply = o2.call("GET", f"/api/default/default/traces/session?{query}")
        assert status == 200, reply
        [listed_session] = [h for h in reply["hits"] if h["session_id"] == session]
        assert listed_session["trace_count"] == 3
        assert listed_session["gen_ai_usage_total_tokens"] == 2 * (5 + 6 + 7)
    finally:
        o2.stop()


@pytest.mark.docker
def test_local_openobserve_names_a_bare_call_tool_and_gives_each_call_its_own_span() -> None:
    if not shutil.which("docker"):
        pytest.fail("this test needs docker")
    o2 = _Local()
    try:
        chat = {
            "_timestamp": 1_700_000_000_000_000,
            "trace_id": secrets.token_hex(16),
            "span_id": secrets.token_hex(8),
            "end_time": 1_700_000_000_800_000_000,
            "gen_ai_output_messages": _reply(
                [(None, None), (None, None), ("call_inv_1", "viking_search")]
            ),
        }
        rows = []
        for index in range(3):
            status, reply = o2.call(
                "POST",
                FUNCTIONS_API + "/test",
                {"function": _function(index), "events": [chat], "trans_type": 0},
            )
            assert status == 200, reply
            [result] = reply["results"]
            rows.append(result["event"])
        bare = rows[:2]
        assert [r["gen_ai_tool_name"] for r in bare] == ["tool", "tool"]
        assert [r["operation_name"] for r in bare] == ["execute_tool tool"] * 2
        assert bare[0]["span_id"] != bare[1]["span_id"]
        assert rows[2]["gen_ai_tool_name"] == "viking_search"
        assert rows[2]["gen_ai_tool_call_id"] == "call_inv_1"
        assert len({r["span_id"] for r in rows} | {chat["span_id"]}) == 4
    finally:
        o2.stop()
