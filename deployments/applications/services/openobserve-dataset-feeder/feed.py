#!/usr/bin/env python3
"""Copy every OpenViking tool call from OpenObserve's traces into a dataset.

OpenObserve cannot link spans to a dataset, and its eval jobs have never scored
these spans on their own: the scheduled tool_calls pipeline writes them, and
every automatic score so far was on a span that arrived from outside.

Each item is tagged with its tool, so an experiment can pick one tool. The
tool's result goes in as the expected output. Posting a span the dataset already
holds changes nothing, so a run needs no state. It still takes OpenObserve about
a second, so a run first skips the spans among the dataset's newest items. An item
deleted in the UI stays deleted.

OpenObserve refuses a span with no arguments, so a run counts those and does not
send them. Only calls before 2026-12-13 lack them.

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


def tool_calls(start: int, end: int) -> list[Json]:
    found: list[Json] = []
    while True:
        query = {
            "sql": CALLS,
            "start_time": start,
            "end_time": end,
            "from": len(found),
            "size": PAGE,
        }
        page = call("_search?type=traces", {"query": query})["hits"]
        found += page
        if len(page) < PAGE:
            return found


def newest_items(path: str, count: int) -> set[str]:
    """The spans behind at least the newest `count` items, deleted ones included."""
    spans: set[str] = set()
    for start in range(0, count, PAGE):
        page = call(f"{path}?includeDeleted=true&from={start}&size={PAGE}")["list"]
        spans |= {item["sourceSpanId"] for item in page if item.get("sourceSpanId")}
        if len(page) < PAGE:
            break
    return spans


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


def main() -> None:
    end = time.time_ns() // 1000
    start = end - int(os.environ["LOOKBACK_HOURS"]) * HOUR_MICROSECONDS
    path = f"datasets/{dataset_id(os.environ['DATASET'])}/items"
    spans = tool_calls(start, end)
    sendable = [span for span in spans if span.get("gen_ai_tool_call_arguments")]
    known = newest_items(path, len(spans) + PAGE)
    added = failed = 0
    for span in sendable:
        if span["span_id"] in known:
            continue
        try:
            added += call(path, item(span))["created"]
        except OSError as error:
            failed += 1
            reason = error.read(300) if isinstance(error, urllib.error.HTTPError) else b""
            print(f"span {span['span_id']}: {error!r} {reason!r}", file=sys.stderr)
    empty = len(spans) - len(sendable)
    print(f"{len(spans)} calls, {added} added, {failed} failed, {empty} without arguments")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
