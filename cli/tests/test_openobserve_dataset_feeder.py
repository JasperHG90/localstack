"""The openobserve-dataset-feeder job: copies OpenViking tool calls into a dataset.

The feed tests run the real script against a local server that answers like
OpenObserve v1.2.0: a telemetry item is posted by span, and posting a span the
dataset holds answers `created: false` (checked live on 2026-12-20).
"""

import base64
import json
import os
import re
import runpy
import sqlite3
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
GUARD_DATASET = "guard_prompts"
LOOP_DATASET = "loop_judgements"


class _OpenObserve:
    def __init__(self) -> None:
        self.spans: list[dict[str, Any]] = []
        self.items: dict[str, dict[str, Any]] = {}
        self.prompts: list[dict[str, Any]] = []
        self.guard_items: list[dict[str, Any]] = []
        self.judgements: list[dict[str, Any]] = []
        self.loop_items: list[dict[str, Any]] = []
        self.refused: set[str] = set()
        self.dropped: set[str] = set()
        self.empty: set[str] = set()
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
                manual = {
                    "/api/default/datasets/8/items": fake.guard_items,
                    "/api/default/datasets/9/items": fake.loop_items,
                }
                if url.path in manual:
                    start = int(parse_qs(url.query)["from"][0])
                    self._answer({"list": manual[url.path][::-1][start : start + 50]})
                    return
                if url.path == "/api/default/datasets/7/items":
                    asked = parse_qs(url.query)
                    assert asked["includeDeleted"] == ["true"]
                    start, size = int(asked["from"][0]), int(asked["size"][0])
                    newest = list(reversed(fake.items))[start : start + size]
                    self._answer({"list": [{"sourceSpanId": span} for span in newest]})
                    return
                assert self.path == "/api/default/datasets"
                names = {"7": DATASET, "8": GUARD_DATASET, "9": LOOP_DATASET}
                self._answer({"list": [{"id": i, "name": name} for i, name in names.items()]})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if self.path == "/api/default/_search?type=traces":
                    query = body["query"]
                    fake.queries.append(query)
                    start = query["from"]
                    held = fake.prompts if "guard_verdict" in query["sql"] else fake.spans
                    if "/systemone" in query["sql"]:
                        held = fake.judgements
                    self._answer({"hits": held[start : start + query["size"]]})
                    return
                if self.path == "/api/default/datasets/8/items":
                    fake.guard_items.append(body)
                    self._answer({"created": True})
                    return
                if self.path == "/api/default/datasets/9/items":
                    fake.loop_items.append(body)
                    self._answer({"created": True})
                    return
                assert self.path == "/api/default/datasets/7/items"
                fake.posts += 1
                if body["refId"] in fake.dropped:
                    self.close_connection = True
                    return
                if body["refId"] in fake.empty:
                    self._answer({"message": "Dataset Item input cannot be empty"}, 400)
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
            "GUARD_DATASET": GUARD_DATASET,
            "GUARD_LOOKBACK_HOURS": "2",
            "LOOP_DATASET": LOOP_DATASET,
            "LOOP_LOOKBACK_HOURS": "3",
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
    assert "3 calls, 1 added, 0 failed, 2 left out" in result.stdout
    assert set(openobserve.items) == {"s1"}


def test_feed_an_input_openobserve_finds_empty_does_not_fail_the_run(
    openobserve: _OpenObserve,
) -> None:
    openobserve.spans, openobserve.empty = [_span(1), _span(2)], {"s1"}
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    assert "2 calls, 1 added, 0 failed, 1 left out" in result.stdout


def test_feed_asks_for_every_openviking_tool_in_the_window(openobserve: _OpenObserve) -> None:
    openobserve.run()
    query, guard, _ = openobserve.queries
    assert guard["end_time"] - guard["start_time"] == 2 * 3_600_000_000
    assert "LIKE '%viking%'" in query["sql"]
    assert query["end_time"] - query["start_time"] == 24 * 3_600_000_000


def _prompt(number: int, **fields: Any) -> dict[str, Any]:
    return {
        "call_id": f"c{number}",
        "trace_id": f"t{number}",
        "called_at": 1000 + number,
        "prompt": f"Message a user sent to an AI assistant:\n\nhello\n\nthere {number}",
        "outcome": 4,
        "hits": "harassment=0.90 (flag), pii=0.80 (monitor)",
        "scores": "harassment=0.90, pii=0.80, hate=0.01",
        "action": "allow",
        "caller": "operator",
        "masked": "false",
        **fields,
    }


def test_feed_adds_each_guarded_prompt_once_with_its_verdict(openobserve: _OpenObserve) -> None:
    openobserve.prompts = [_prompt(n) for n in range(60)] + [_prompt(60, outcome=3, hits="")]
    for _ in range(2):
        result = openobserve.run()
        assert result.returncode == 0, result.stderr
    assert len(openobserve.guard_items) == 61
    first, last = openobserve.guard_items[0], openobserve.guard_items[-1]
    assert first["entryPoint"] == "manual"
    assert first["input"] == "hello\n\nthere 0"
    assert first["tags"] == ["flag", "operator", "harassment", "pii"]
    assert first["expectedOutput"] == {
        "verdict": "flag",
        "hits": "harassment=0.90 (flag), pii=0.80 (monitor)",
        "scores": {"harassment": 0.9, "pii": 0.8, "hate": 0.01},
    }
    assert first["metadata"]["trace_id"] == "t0"
    assert last["tags"] == ["pass", "operator"]


def test_feed_adds_a_repeated_text_once(openobserve: _OpenObserve) -> None:
    text = "Message a user sent to an AI assistant:\n\nsame"
    openobserve.prompts = [_prompt(1, prompt=text), _prompt(2, prompt=text), _prompt(3)]
    assert "3 calls, 2 added, 0 failed, 1 left out" in openobserve.run().stdout
    openobserve.prompts.append(_prompt(4, prompt=text))
    assert "4 calls, 0 added" in openobserve.run().stdout
    assert [i["metadata"]["span_id"] for i in openobserve.guard_items] == ["c1", "c3"]


def test_feed_takes_an_openviking_prompt_only_when_a_policy_was_hit(
    openobserve: _OpenObserve,
) -> None:
    openobserve.prompts = [
        _prompt(1, caller="openviking", outcome=3, hits=""),
        _prompt(2, caller="openviking"),
        _prompt(3, outcome=3, hits=""),
    ]
    assert "3 calls, 2 added, 0 failed, 1 left out" in openobserve.run().stdout
    assert [i["metadata"]["span_id"] for i in openobserve.guard_items] == ["c2", "c3"]


@pytest.mark.parametrize("masked", ["true", None])
def test_feed_leaves_out_a_prompt_that_may_hold_a_secret(
    openobserve: _OpenObserve, masked: str | None
) -> None:
    openobserve.prompts = [_prompt(1, masked=masked), _prompt(2)]
    result = openobserve.run()
    assert "2 calls, 1 added, 0 failed, 1 left out" in result.stdout
    assert [i["metadata"]["span_id"] for i in openobserve.guard_items] == ["c2"]


COLUMNS = (
    "trace_id span_id _timestamp guard_call_span_id guard_input guard_verdict guard_hits "
    "guard_scores guard_detail guard_action gateway_caller gateway_masked guard_prompt_masked "
    "gen_ai_request_model"
).split()
# What the gateway did, then llm-guard's (verdict, detail) per try, then the dashboard's
# label and the feeder's outcome, or None when the dataset must not get the prompt.
CALLS: dict[str, tuple[str, list[tuple[str, str]], str, int | None]] = {
    "clean": ("allow", [("pass", "")], "passed, clean", 3),
    "flagged": ("allow", [("flag", "")], "passed, flagged", 4),
    "blocked": ("audit", [("block", "")], "passed, would block", 5),
    "rejected": ("reject", [("block", "")], "BLOCKED", 5),
    "retried": ("audit", [("failed", "slow"), ("block", "")], "passed, would block", 5),
    "failed": ("failOpen", [("failed", "slow")], "passed, NOT CHECKED", None),
    "guard down": ("failOpen", [], "passed, NOT CHECKED", None),
    "span lost": ("allow", [], "passed, scores unknown", None),
    "span lost on a block": ("audit", [], "passed, would block", None),
    "tool result": ("allow", [("skip", "the last message is not a user's")], "", None),
    "judge": ("allow", [("skip", "caller is not checked")], "", None),
}


@pytest.fixture
def spans() -> Iterator[sqlite3.Connection]:
    """The spans of CALLS, in one trace. SQLite stands in for OpenObserve's engine."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.create_function("btrim", 2, lambda text, characters: text and text.strip(characters))
    db.create_function("chr", 1, chr)
    db.create_function("encode", 2, lambda text, _: base64.b64encode(text.encode()).decode())
    db.create_function("concat", -1, lambda *parts: "".join(parts))
    db.create_function("histogram", 1, lambda _: 0)
    db.execute(f'CREATE TABLE "default" ({", ".join(COLUMNS)})')

    def insert(**span: Any) -> None:
        row = {"trace_id": "t", **span}
        db.execute(
            f'INSERT INTO "default" ({", ".join(row)}) VALUES ({", ".join("?" * len(row))})',
            list(row.values()),
        )

    for at, (name, (action, tries, _, _)) in enumerate(CALLS.items()):
        text = "" if name == "tool result" else f"{LABEL}\n\n{name}"
        insert(
            span_id=name,
            _timestamp=at,
            guard_action=action,
            guard_input=text,
        )
        for n, (verdict, detail) in enumerate(tries):
            hits = "hate=0.90 (block)" if verdict in ("block", "flag") else ""
            insert(
                span_id=f"{name} try {n}",
                _timestamp=at,
                guard_call_span_id=name,
                guard_verdict=verdict,
                guard_detail=detail,
                guard_hits=hits,
                guard_scores="hate=0.90",
                guard_prompt_masked="false",
            )
    yield db
    db.close()


LABEL = "Message a user sent to an AI assistant:"


def test_a_prompt_row_links_to_its_trace_and_logs(spans: sqlite3.Connection) -> None:
    board = json.loads((APPS / "openobserve" / "dashboards" / "llm-guard.json").read_text())
    for panel in board["tabs"][0]["panels"][1:3]:
        query = panel["queries"][0]
        aliases = {f["label"]: f["alias"] for f in query["fields"]["x"]}
        row = spans.execute(query["query"]).fetchone()
        trace = row[aliases["trace"]]
        search = base64.b64decode(row[aliases["log search"]]).decode()
        assert search.strip() == f"trace_id='{trace}'"
        trace_link, logs_link = (d["data"]["url"] for d in panel["config"]["drilldown"])
        assert f'trace_id=${{row.field["{aliases["trace"]}"]}}' in trace_link
        assert f'query=${{row.field["{aliases["log search"]}"]}}' in logs_link


def test_a_prompt_with_a_secret_stays_out_of_the_dataset(openobserve: _OpenObserve) -> None:
    openobserve.prompts = [
        _prompt(1, masked="true"),
        _prompt(2, masked=None),
        _prompt(3, hits="secrets=0.90 (flag)"),
        _prompt(4),
    ]
    openobserve.run()
    assert [i["metadata"]["span_id"] for i in openobserve.guard_items] == ["c4"]


def test_the_dashboard_hides_a_prompt_with_a_masked_secret(spans: sqlite3.Connection) -> None:
    spans.execute(
        """UPDATE "default" SET guard_prompt_masked = 'true' WHERE span_id = 'blocked try 0'"""
    )
    spans.execute("""UPDATE "default" SET gateway_masked = 'true' WHERE span_id = 'guard down'""")
    board = json.loads((APPS / "openobserve" / "dashboards" / "llm-guard.json").read_text())
    shown = [
        [r["x_axis_3"] for r in spans.execute(panel["queries"][0]["query"])]
        for panel in board["tabs"][0]["panels"][1:3]
    ]
    assert [texts.count("(held a secret, see the trace)") for texts in shown] == [1, 2]
    assert not {"blocked", "guard down"} & set(sum(shown, []))


def test_policy_panels_count_calls_and_not_tries_or_transcripts() -> None:
    board = json.loads((APPS / "openobserve" / "dashboards" / "llm-guard.json").read_text())
    policy_panels = [p for p in board["tabs"][0]["panels"] if "_polic" in p["id"]]
    assert len(policy_panels) == 2
    for panel in policy_panels:
        sql = panel["queries"][0]["query"]
        assert "GROUP BY trace_id, call_id" in sql
        assert "prompt != '' AND prompt NOT LIKE '%<transcript>%'" in sql


def test_auto_mode_transcripts_are_not_shown_as_prompts(
    spans: sqlite3.Connection, openobserve: _OpenObserve
) -> None:
    text = f"{LABEL}\n\n<transcript>\nold words</transcript>"
    spans.execute('UPDATE "default" SET guard_input = ? WHERE span_id = ?', (text, "blocked"))
    board = json.loads((APPS / "openobserve" / "dashboards" / "llm-guard.json").read_text())
    for panel in board["tabs"][0]["panels"][1:3]:
        rows = spans.execute(panel["queries"][0]["query"]).fetchall()
        assert rows and not [r for r in rows if "old words" in r["x_axis_3"]]
    openobserve.prompts = [_prompt(1, prompt=text), _prompt(2)]
    openobserve.run()
    assert [i["metadata"]["span_id"] for i in openobserve.guard_items] == ["c2"]


def test_feed_query_takes_only_scored_prompts_with_the_worst_verdict(
    spans: sqlite3.Connection,
) -> None:
    sql = runpy.run_path(str(SCRIPT))["PROMPTS"]
    rows = {row["call_id"]: row for row in spans.execute(sql)}
    assert {name: row["outcome"] for name, row in rows.items()} == {
        name: outcome for name, (*_, outcome) in CALLS.items() if outcome
    }
    assert rows["retried"]["prompt"].endswith("retried")
    assert rows["retried"]["hits"] == "hate=0.90 (block)"


def test_dashboard_says_what_happened_to_each_call(spans: sqlite3.Connection) -> None:
    board = json.loads((APPS / "openobserve" / "dashboards" / "llm-guard.json").read_text())
    panels = {p["title"]: p["queries"][0]["query"] for p in board["tabs"][0]["panels"]}
    every = {r["x_axis_3"]: r["x_axis_2"] for r in spans.execute(panels["Every prompt"])}
    assert every == {name: label for name, (_, _, label, _) in CALLS.items() if label}
    hits = {r["x_axis_3"] for r in spans.execute(panels["Prompts that hit a policy"])}
    assert hits == {"flagged", "blocked", "rejected", "retried"}
    counts = {r["breakdown_1"]: r["y_axis_1"] for r in spans.execute(panels["Results over time"])}
    assert sum(counts.values()) == len(CALLS)
    assert counts["passed, no new prompt"] == counts["passed, caller is not checked"] == 1


QUESTIONS = (
    "review.again",
    "review.repeat",
    "review.hides-defect",
    "review.reviewers",
    "ask.route",
    "plan.split",
)
YES = {"type": "noul", "noul": 0.8}
QUOTE = "review.hides-defect-quote"


def _decision(
    span_id: str, answers: dict[str, Any] | None, state: Any = "a plan", **fields: Any
) -> dict[str, Any]:
    """A decision call's span, as agentgateway writes it (spike:loop-judgements-dataset/1)."""

    def message(role: str, content: Any) -> str:
        inner = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        message = [{"role": role, "content": inner}]
        return json.dumps(message, ensure_ascii=False, separators=(",", ":"))

    questions = {name: {"type": "noul", "instructions": f"{name}?"} for name in answers or YES}
    return {
        "span_id": span_id,
        "trace_id": f"trace of {span_id}",
        "_timestamp": 1000,
        "url_path": "/v1/systemone",
        "gen_ai_operation_name": "chat",
        "gen_ai_request_model": "typesafe/jev-latest",
        "gateway_caller": "local-dev",
        "gateway_masked": "false",
        "gen_ai_input_messages": message("user", {"state": state, "questions": questions}),
        "gen_ai_output_messages": answers and message("assistant", answers),
        **fields,
    }


def _judgements(*stored: dict[str, Any]) -> list[dict[str, Any]]:
    """What the feeder's own query finds among the stored spans."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.create_function("strpos", 2, lambda text, part: text and text.find(part) + 1)
    columns = list(_decision("", YES))
    db.execute(f'CREATE TABLE "default" ({", ".join(columns)})')
    db.executemany(
        f'INSERT INTO "default" VALUES ({", ".join("?" * len(columns))})',
        [[span[column] for column in columns] for span in stored],
    )
    found = [dict(row) for row in db.execute(runpy.run_path(str(SCRIPT))["JUDGEMENTS"])]
    db.close()
    return found


def _found(*stored: dict[str, Any]) -> list[str]:
    return [row["span_id"] for row in _judgements(*stored, _decision("real", {"plan.split": YES}))]


QUOTED = {"questions": {"plan.split": {"type": "noul"}}, "answers": {"plan.split": YES}}


def test_judgement_query_finds_all_six_questions() -> None:
    found = _judgements(*(_decision(name, {name: YES}) for name in QUESTIONS))
    assert sorted(row["span_id"] for row in found) == sorted(QUESTIONS)


def test_judgement_query_leaves_out_llm_guard_calls_that_quote_one() -> None:
    policies = APPS / "services" / "llm-guard" / "policies"
    answers = {policy.stem: YES for policy in policies.iterdir()}
    assert answers
    states = ("hello", QUOTED, json.dumps(QUOTED))
    calls = [_decision(f"guard {n}", answers, state) for n, state in enumerate(states)]
    assert _found(*calls) == ["real"]


def test_judgement_query_leaves_out_scorer_calls_that_quote_one() -> None:
    calls = [_decision(f"scorer {n}", {"score": YES}, s) for n, s in enumerate((QUOTED, "text"))]
    assert _found(*calls, _decision("quoted text", {"score": YES}, json.dumps(QUOTED))) == ["real"]


def test_judgement_query_leaves_out_a_chat_reply_that_quotes_an_answer() -> None:
    assert _found(_decision("chat", {"plan.split": YES}, url_path="/v1/chat/completions")) == [
        "real"
    ]


def test_judgement_query_leaves_out_a_call_without_an_answer() -> None:
    assert _found(_decision("refused", None)) == ["real"]


def test_feed_adds_a_judgement_with_its_state_question_and_answer(
    openobserve: _OpenObserve,
) -> None:
    state = {"plan": 'say "één"\nand <this>', "goals": [1, {"id": "G1"}]}
    openobserve.judgements = _judgements(_decision("s", {"plan.split": YES}, state))
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    (item,) = openobserve.loop_items
    assert item["entryPoint"] == "manual"
    assert item["input"] == {
        "state": state,
        "question": {"type": "noul", "instructions": "plan.split?"},
    }
    assert item["expectedOutput"] == YES


def test_feed_names_the_question_model_caller_and_span_of_a_judgement(
    openobserve: _OpenObserve,
) -> None:
    openobserve.judgements = _judgements(_decision("s", {"plan.split": YES}))
    openobserve.run()
    (item,) = openobserve.loop_items
    assert item["tags"] == ["plan.split", "local-dev"]
    assert item["metadata"] == {
        "span_id": "s",
        "trace_id": "trace of s",
        "called_at": 1000,
        "caller": "local-dev",
        "model": "typesafe/jev-latest",
    }


def test_feed_keeps_the_same_judgement_asked_twice(openobserve: _OpenObserve) -> None:
    for spans, items in ((("a", "b"), 2), (("a", "b", "c"), 3)):
        openobserve.judgements = _judgements(*(_decision(s, {"plan.split": YES}) for s in spans))
        result = openobserve.run()
        assert result.returncode == 0, result.stderr
        assert len(openobserve.loop_items) == items


def test_feed_second_run_adds_no_judgement_again(openobserve: _OpenObserve) -> None:
    calls = [_decision(f"s{n}", {"ask.route": YES}, f"ask {n}") for n in range(120)]
    openobserve.judgements = _judgements(*calls)
    for _ in range(2):
        result = openobserve.run()
        assert result.returncode == 0, result.stderr
        assert len(openobserve.loop_items) == 120


def test_the_quote_companion_gets_no_item(openobserve: _OpenObserve) -> None:
    quote = {"type": "choice", "choice": "s7", "probabilities": {"s7": 0.9}}
    openobserve.judgements = _judgements(
        _decision("both", {QUOTE: quote, "review.hides-defect": YES}),
        _decision("quote only", {QUOTE: quote}),
    )
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    (item,) = openobserve.loop_items
    assert item["metadata"]["span_id"] == "both"
    assert item["tags"] == ["review.hides-defect", "local-dev"]
    assert item["expectedOutput"] == YES


def test_a_judgement_that_holds_masked_text_is_left_out(openobserve: _OpenObserve) -> None:
    openobserve.judgements = _judgements(
        _decision("in state", {"plan.split": YES}, {"plan": "key <masked>"}),
        _decision("in answer", {"review.repeat": {"type": "choice", "choice": "<masked>"}}),
        _decision("clean", {"plan.split": YES}),
    )
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    assert [item["metadata"]["span_id"] for item in openobserve.loop_items] == ["clean"]


def test_feed_fills_all_three_datasets_in_one_run(openobserve: _OpenObserve) -> None:
    openobserve.spans, openobserve.prompts = [_span(1)], [_prompt(2)]
    openobserve.judgements = _judgements(_decision("s3", {"plan.split": YES}))
    result = openobserve.run()
    assert result.returncode == 0, result.stderr
    assert list(openobserve.items) == ["s1"]
    assert [item["metadata"]["span_id"] for item in openobserve.guard_items] == ["c2"]
    assert [item["metadata"]["span_id"] for item in openobserve.loop_items] == ["s3"]


def test_feed_looks_back_for_judgements_past_a_failed_run(openobserve: _OpenObserve) -> None:
    openobserve.run()
    (query,) = (q for q in openobserve.queries if "/systemone" in q["sql"])
    assert query["end_time"] - query["start_time"] == 3 * 3_600_000_000
    hours = re.search(r'LOOP_LOOKBACK_HOURS\s*=\s*"(\d+)"', JOBSPEC.read_text())
    assert hours and int(hours[1]) >= 1


def test_job_fills_the_loop_judgements_dataset_in_git() -> None:
    file = APPS / "openobserve" / "evals" / "datasets" / "loop_judgements.json"
    assert json.loads(file.read_text())["name"] == LOOP_DATASET
    services = (APPS / "services.tf").read_text()
    assert re.search(rf'loop_judgements_dataset\s*= "{LOOP_DATASET}"', services)
    assert re.search(r"loop_dataset\s*= local\.loop_judgements_dataset", services)
    assert re.search(r'LOOP_DATASET\s*= "\$\{loop_dataset\}"', JOBSPEC.read_text())
    assert 'os.environ["LOOP_DATASET"]' in SCRIPT.read_text()


def test_feeder_login_may_write_the_loop_judgements_dataset() -> None:
    services = (APPS / "services.tf").read_text()
    names = dict(re.findall(r'(\w+_dataset)\s*= "(\w+)"', services))
    secrets = (APPS / "secrets.tf").read_text()
    login = secrets.split('"terraform_data" "openobserve_dataset_feeder_login"')[1]
    grants = re.findall(r'"dataset:@\$\{local\.(\w+)\}=(\w+)"', login.split('\nresource "')[0])
    assert {(names[local], permission) for local, permission in grants} == {
        (dataset, permission)
        for dataset in (DATASET, GUARD_DATASET, LOOP_DATASET)
        for permission in ("AllowGet", "AllowPut")
    }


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


def test_job_runs_every_five_minutes_and_looks_back_further() -> None:
    jobspec = JOBSPEC.read_text()
    assert re.search(r'crons\s*=\s*\["\*/5 \* \* \* \*"\]', jobspec)
    assert re.search(r"prohibit_overlap\s*=\s*true", jobspec)
    assert re.search(r'LOOKBACK_HOURS\s*=\s*"168"', jobspec)


def test_job_datasets_are_the_ones_in_git() -> None:
    services = (APPS / "services.tf").read_text()
    for local, dataset in (
        ("openviking_calls", DATASET),
        ("guard_prompts", GUARD_DATASET),
        ("loop_judgements", LOOP_DATASET),
    ):
        name = re.search(rf'{local}_dataset\s*= "(\w+)"', services)
        assert name
        file = APPS / "openobserve" / "evals" / "datasets" / f"{name[1]}.json"
        assert json.loads(file.read_text())["name"] == name[1] == dataset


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
    elif leaf == "providers":
        out = {"list": [{"id": "10", "name": "gateway decisions"}, {"id": "11", "name": "gateway"}]}
    elif url.path == "/api/v2/default/folders/prompts":
        folders = [{"folderId": "default", "name": "default"}, {"folderId": "12", "name": "own"}]
        out = {"list": folders}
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
        self.errors = ""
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

    def run(self, *more: str) -> int:
        self.path.write_text(json.dumps(self.state))
        result = subprocess.run(
            ["bash", str(LOGIN_SCRIPT), "node", "/no/key", "secret", "default/openobserve/root"]
            + ["default/feeder/login", ACCOUNT, "dataset_feeder", "dataset:_all_default=AllowList"]
            + ["traces:default=AllowGet", "dataset:@calls=AllowGet", "dataset:@calls=AllowPut"]
            + list(more),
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
        self.errors = result.stderr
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


def test_login_finds_a_provider_and_a_prompt_folder_by_name(login: _Login) -> None:
    assert login.run("provider:@gateway=AllowGet", "pfolder:@own=AllowPost") == 0
    granted = {(g["object"], g["permission"]) for g in login.state["grant"]["add"]}
    assert {("provider:11", "AllowGet"), ("pfolder:12", "AllowPost")} <= granted
    assert not [o for o, _ in granted if "@" in o]


@pytest.mark.parametrize(
    ("grant", "error"),
    [
        ("provider:@gone=AllowGet", "openobserve has no provider gone"),
        ("pfolder:@gone=AllowPost", "openobserve has no prompt folder gone"),
    ],
)
def test_login_stops_when_a_provider_or_prompt_folder_is_missing(
    login: _Login, grant: str, error: str
) -> None:
    assert login.run(grant) != 0
    assert error in login.errors
    assert login.state["accounts"] == login.state["roles"] == []
    assert login.state["vault"] == {"user": "unset", "token": "unset"}
    assert "grant" not in login.state and login.state["rotations"] == 0


def test_login_refuses_to_look_up_another_kind_by_name(login: _Login) -> None:
    assert login.run("scorer:@calls=AllowPut") != 0
    assert "cannot look up a scorer by name" in login.errors
    assert login.state["accounts"] == login.state["roles"] == []


def test_login_recovers_when_a_run_fails_after_making_the_account(login: _Login) -> None:
    login.state["vault"] = {"user": ACCOUNT, "token": "stale-from-a-wiped-volume"}
    login.state["roles_down"] = True
    assert login.run() != 0
    assert login.state["accounts"] == [ACCOUNT]
    login.state["roles_down"] = False
    assert login.run() == 0
    assert login.state["vault"]["token"] == "Token-1"
