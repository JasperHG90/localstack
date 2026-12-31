#!/usr/bin/env python3
"""Copy OpenViking tool calls, guarded prompts and loop judgements from traces into datasets.

OpenObserve cannot link spans to a dataset, and its eval jobs have never scored
these spans on their own: the scheduled tool_calls pipeline writes them, and
every automatic score so far was on a span that arrived from outside.

Each item is tagged with its tool, so an experiment can pick one tool. The
tool's result goes in as the expected output. Posting a span the dataset already
holds changes nothing, so a run needs no state. It still takes OpenObserve about
a second, so a run first skips the spans among the dataset's newest items. An item
deleted in the UI stays deleted.

OpenObserve refuses a span with no arguments, so a run counts those and does not
send them. It also refuses arguments it finds empty, and those count as left out.

A guarded prompt is one user message llm-guard scored: the message is the input and
the guard model's verdict and scores are the output. It leaves out the chat's
history, which only a "manual" item can do: a "telemetry" one takes the whole input
of its span. OpenObserve does not spot a repeat of those, so
the call's span id goes in the metadata and a run looks for it there. Only the first
call with a given text goes in: Hermes sends each message to a second model for a
title. A run compares with the newest items, so an old text can return. The trace has
the prompt as the caller sent it, so two kinds are left out, because a dataset
keeps its items for good: one in which the gateway masked a secret, and one that hit
the "secrets" policy, such as a plain password no pattern matches.

A loop judgement is one question the loop harness put to a decision model, with the
model's answer as the output. The same question about the same state is a new judgement
each time, so nothing is compared by text. The gateway masks secrets in the trace of
such a call, and a judgement that held one is left out.

Nomad reads this file inside a jobspec, so it must not hold a dollar sign or
percent sign followed by a brace, or two opening braces in a row.

Stdlib only, so it runs on a stock python image with no build.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

PAGE = 50
HOUR_MICROSECONDS = 3_600_000_000
CALLS = """
SELECT span_id, trace_id, _timestamp, gen_ai_tool_name, gen_ai_tool_call_arguments,
       gen_ai_tool_call_result, gen_ai_agent_name, gen_ai_conversation_id
FROM "default"
WHERE gen_ai_operation_name = 'execute_tool' AND gen_ai_tool_name LIKE '%viking%'
ORDER BY _timestamp, span_id
"""

# llm-guard's span names the span of the call it checked, so grouping by that id
# puts its verdict and the gateway's prompt in one row. A retried call has several
# such spans, and the most serious verdict counts: a failed first try is no result.
VERDICTS = {3: "pass", 4: "flag", 5: "block"}
PROMPTS = """
SELECT trace_id, call_id, max(_timestamp) AS called_at, max(guard_input) AS prompt,
       max(CASE guard_verdict WHEN 'block' THEN 5 WHEN 'flag' THEN 4 WHEN 'pass' THEN 3
           ELSE 0 END) AS outcome, max(guard_hits) AS hits, max(guard_scores) AS scores,
       max(guard_action) AS action, max(gateway_caller) AS caller,
       max(guard_prompt_masked) AS masked
FROM (SELECT *, coalesce(guard_call_span_id, span_id) AS call_id FROM "default"
      WHERE guard_action IS NOT NULL OR guard_verdict IS NOT NULL)
GROUP BY trace_id, call_id
HAVING max(CASE WHEN guard_verdict IN ('pass', 'flag', 'block') THEN 1 ELSE 0 END) = 1
   AND max(guard_input) != ''
ORDER BY called_at, call_id
"""

# Its prompts are templates around documents, dozens an hour, and would bury the
# others. One that hits a policy still goes in.
ONLY_HITS = "openviking"
# Claude Code's auto mode sends the whole chat as one message to a second model that
# judges its next step. Each user message in it was scored when it was typed.
TRANSCRIPT = "<transcript>"

# llm-guard and OpenObserve's scorers ask decision models too, so a loop call is known by
# the question it got an answer to. In the span the answers are JSON inside a JSON
# string, hence the backslashes. A name in the input would also match a call that quotes one.
QUESTIONS = (
    "review.again",
    "review.repeat",
    "review.hides-defect",
    "review.reviewers",
    "ask.route",
    "plan.split",
)
ANSWERED = " OR ".join(
    f"strpos(gen_ai_output_messages, '\\\"{name}\\\":') > 0" for name in QUESTIONS
)
JUDGEMENTS = f"""
SELECT span_id, trace_id, _timestamp, gateway_caller, gen_ai_request_model,
       gen_ai_input_messages, gen_ai_output_messages
FROM "default"
WHERE url_path LIKE '%/systemone' AND ({ANSWERED})
ORDER BY _timestamp, span_id
"""
MASKED = "<masked>"

Json = dict[str, Any]


def call(path: str, body: Json | None = None) -> Json:
    login = os.environ["OPENOBSERVE_USER"] + ":" + os.environ["OPENOBSERVE_TOKEN"]
    request = urllib.request.Request(
        os.environ["OPENOBSERVE_URL"] + "/api/default/" + path,
        json.dumps(body).encode() if body is not None else None,
        {
            "content-type": "application/json",
            "authorization": "Basic " + base64.b64encode(login.encode()).decode(),
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result: Json = json.load(response)
    return result


def dataset_id(name: str) -> str:
    for dataset in call("datasets")["list"]:
        if dataset["name"] == name:
            return str(dataset["id"])
    sys.exit(f"no dataset named {name}")


def rows(sql: str, start: int, end: int) -> list[Json]:
    found: list[Json] = []
    while True:
        query = {
            "sql": sql,
            "start_time": start,
            "end_time": end,
            "from": len(found),
            "size": PAGE,
        }
        page = call("_search?type=traces", {"query": query})["hits"]
        found += page
        if len(page) < PAGE:
            return found


def newest_items(path: str, count: int) -> tuple[set[str], set[str]]:
    """The spans and texts of at least the newest `count` items, deleted ones included."""
    spans: set[str] = set()
    texts: set[str] = set()
    for start in range(0, count, PAGE):
        page = call(f"{path}?includeDeleted=true&from={start}&size={PAGE}")["list"]
        for held in page:
            span = held.get("sourceSpanId") or (held.get("metadata") or {}).get("span_id")
            if span:
                spans.add(span)
            if isinstance(held.get("input"), str):
                texts.add(held["input"])
        if len(page) < PAGE:
            break
    return spans, texts


def item(span: Json) -> Json:
    result = span.get("gen_ai_tool_call_result")
    body: Json = {
        "entryPoint": "telemetry",
        "refType": "span",
        "refId": span["span_id"],
        "sourceStream": "default",
        "refTraceStartTime": span["_timestamp"],
        "tags": [span["gen_ai_tool_name"]],
        "metadata": {
            "trace_id": span["trace_id"],
            "agent": span.get("gen_ai_agent_name"),
            "conversation_id": span.get("gen_ai_conversation_id"),
            "called_at": span["_timestamp"],
        },
    }
    if result is not None:
        body["expectedOutput"] = result
    return body


def prompt_item(row: Json) -> Json:
    verdict = VERDICTS[row["outcome"]]
    hits = [hit.split("=")[0] for hit in (row.get("hits") or "").split(", ") if hit]
    return {
        "entryPoint": "manual",
        "input": row["prompt"].split("\n\n", 1)[-1].strip(),
        "expectedOutput": {
            "verdict": verdict,
            "hits": row.get("hits") or "",
            "scores": {n: float(s) for n, s in (p.split("=") for p in row["scores"].split(", "))},
        },
        "tags": [verdict, row.get("caller") or "unknown", *hits],
        "metadata": {
            "span_id": row["call_id"],
            "trace_id": row["trace_id"],
            "called_at": row["called_at"],
            "caller": row.get("caller"),
            "gateway_action": row.get("action"),
        },
    }


def judgement_item(span: Json) -> Json:
    asked, answers = (
        json.loads(json.loads(span[field])[0]["content"])
        for field in ("gen_ai_input_messages", "gen_ai_output_messages")
    )
    name = next(name for name in QUESTIONS if name in answers)
    caller = span.get("gateway_caller") or "unknown"
    return {
        "entryPoint": "manual",
        "input": {"state": asked["state"], "question": asked["questions"][name]},
        "expectedOutput": answers[name],
        "tags": [name, caller],
        "metadata": {
            "span_id": span["span_id"],
            "trace_id": span["trace_id"],
            "called_at": span["_timestamp"],
            "caller": caller,
            "model": span.get("gen_ai_request_model"),
        },
    }


def add(name: str, found: int, items: dict[str, Json]) -> bool:
    """Post the items, keyed by span, that the dataset lacks. False when one failed."""
    path = f"datasets/{dataset_id(name)}/items"
    spans, texts = newest_items(path, found + PAGE)
    added = failed = 0
    left_out = found - len(items)
    for span, body in items.items():
        if span in spans:
            continue
        text = body.get("input")
        # Only a prompt is text here. The first verdict stays, even after a policy change.
        if isinstance(text, str) and text in texts:
            left_out += 1
            continue
        try:
            added += call(path, body)["created"]
            if isinstance(text, str):
                texts.add(text)
        except OSError as error:
            reason = error.read(300) if isinstance(error, urllib.error.HTTPError) else b""
            if b"input cannot be empty" in reason:
                left_out += 1
                continue
            failed += 1
            print(f"span {span}: {error!r} {reason!r}", file=sys.stderr)
    print(f"{name}: {found} calls, {added} added, {failed} failed, {left_out} left out")
    return not failed


def main() -> None:
    end = time.time_ns() // 1000
    calls = rows(CALLS, end - int(os.environ["LOOKBACK_HOURS"]) * HOUR_MICROSECONDS, end)
    with_arguments = {c["span_id"]: item(c) for c in calls if c.get("gen_ai_tool_call_arguments")}
    done = add(os.environ["DATASET"], len(calls), with_arguments)

    start = end - int(os.environ["GUARD_LOOKBACK_HOURS"]) * HOUR_MICROSECONDS
    prompts = rows(PROMPTS, start, end)
    kept = {
        p["call_id"]: prompt_item(p)
        for p in prompts
        if p.get("masked") == "false"
        and "secrets=" not in (p.get("hits") or "")
        and TRANSCRIPT not in p["prompt"]
        and (p.get("hits") or p.get("caller") != ONLY_HITS)
    }
    done &= add(os.environ["GUARD_DATASET"], len(prompts), kept)

    start = end - int(os.environ["LOOP_LOOKBACK_HOURS"]) * HOUR_MICROSECONDS
    judgements = rows(JUDGEMENTS, start, end)
    unmasked = {
        j["span_id"]: judgement_item(j)
        for j in judgements
        if MASKED not in j["gen_ai_input_messages"] + j["gen_ai_output_messages"]
    }
    done &= add(os.environ["LOOP_DATASET"], len(judgements), unmasked)
    if not done:
        sys.exit(1)


if __name__ == "__main__":
    main()
