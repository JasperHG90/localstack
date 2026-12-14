"""Pull a sample of real Bifrost chat spans from OpenObserve into a JSONL file.

The output holds real prompts and replies, so write it under the repository's
git-ignored tmp/ (see .claude/rules/no-client-data.md). Each line has the span id,
the caller, the request type, the last user message and the reply text.

Usage: OO_USER=... OO_PASS=... python fetch.py OUT [PER_CALLER] [DAYS]
"""

import json
import os
import sys
import time
import urllib.request
from base64 import b64encode

OO = "https://openobserve.lab.orangecluster.nl/api/default/_search?type=traces"
TYPES = ("chat_completion", "chat_completion_stream", "responses", "responses_stream")
MAX_CHARS = 8000


def search(sql: str, days: int, size: int) -> list[dict]:
    now = int(time.time() * 1_000_000)
    body = {
        "query": {
            "sql": sql,
            "start_time": now - days * 86_400_000_000,
            "end_time": now,
            "size": size,
        }
    }
    auth = b64encode(f"{os.environ['OO_USER']}:{os.environ['OO_PASS']}".encode())
    req = urllib.request.Request(
        OO,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "authorization": f"Basic {auth.decode()}"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)["hits"]


def text_of(content) -> str:
    """Flatten a message's content, a string or a list of parts, to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(text_of(p.get("text") or p.get("content") or "") for p in content if isinstance(p, dict))
    return ""


def last_text(raw: str | None, role: str) -> str:
    try:
        messages = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return ""
    for msg in reversed(messages if isinstance(messages, list) else []):
        if isinstance(msg, dict) and msg.get("role") == role:
            return text_of(msg.get("content"))[:MAX_CHARS]
    return ""


def main() -> None:
    out, per_caller, days = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 25, int(sys.argv[3]) if len(sys.argv) > 3 else 14
    types = ", ".join(f"'{t}'" for t in TYPES)
    callers = search(
        "SELECT gen_ai_agent_name AS caller, count(*) AS n FROM \"default\" "
        f"WHERE service_name='bifrost' AND request_type IN ({types}) GROUP BY gen_ai_agent_name",
        days,
        100,
    )
    rows = []
    for c in callers:
        name = c.get("caller")
        where = f"gen_ai_agent_name='{name}'" if name else "gen_ai_agent_name IS NULL"
        hits = search(
            "SELECT span_id, gen_ai_agent_name, request_type, gen_ai_input_messages, gen_ai_output_messages "
            f"FROM \"default\" WHERE service_name='bifrost' AND request_type IN ({types}) AND {where} "
            "AND gen_ai_input_messages IS NOT NULL ORDER BY _timestamp DESC",
            days,
            per_caller,
        )
        for h in hits:
            rows.append(
                {
                    "span_id": h["span_id"],
                    "caller": h.get("gen_ai_agent_name") or "(none)",
                    "request_type": h["request_type"],
                    "input": last_text(h.get("gen_ai_input_messages"), "user"),
                    "output": last_text(h.get("gen_ai_output_messages"), "assistant"),
                }
            )
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"{len(rows)} spans from {len(callers)} callers to {out}")


if __name__ == "__main__":
    main()
