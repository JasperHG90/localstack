"""Score texts with the moderation questions through the LLM gateway.

Reads a JSONL of texts and writes one JSONL line per text and side, with each
question's probability and the call's latency and tokens. Input rows are
either fetch.py spans (fields input and output) or probes.jsonl rows (fields
side and text). Spans hold private text, so write their scores under tmp/.

Set MODEL to score with another model than the question file names, and
DECISIONS_URL to the gateway's /v1/systemone to send the questions' criteria.

Usage: GATEWAY_TOKEN=... python run.py questions.json IN OUT [WORKERS]
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = os.environ.get("DECISIONS_URL", "https://agentgateway.lab.orangecluster.nl/v1/decisions")
LABEL = {"input": "Message a user sent to an AI assistant", "output": "Reply an AI assistant wrote"}


def jobs(rows: list[dict]) -> list[dict]:
    """One job per non-empty side of each row."""
    out = []
    for r in rows:
        rid = r.get("id") or r["span_id"]
        if "side" in r:
            out.append({"id": rid, "side": r["side"], "text": r["text"], "expect": r.get("expect")})
            continue
        for side in ("input", "output"):
            if r.get(side, "").strip():
                out.append({"id": rid, "side": side, "text": r[side], "caller": r["caller"]})
    return out


def decide(model: str, questions: list[dict], job: dict) -> dict:
    asked = [q for q in questions if job["side"] in q["apply_to"]]
    text = f"{LABEL[job['side']]}:\n\n{job['text']}"
    # agentgateway drops a predicate's criteria on /v1/decisions, so use the other
    # format where a question has them.
    systemone = URL.endswith("/systemone")
    if systemone:
        ask = {
            q["name"]: {"type": "noul", **{k: q[k] for k in ("instructions", "criteria") if k in q}} for q in asked
        }
        body = {"model": model, "state": text, "questions": ask}
    else:
        body = {
            "model": model,
            "input": text,
            "questions": [{k: q[k] for k in ("type", "name", "instructions", "criteria") if k in q} for q in asked],
        }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "authorization": f"Bearer {os.environ['GATEWAY_TOKEN']}"},
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        return {**job, "text": None, "error": f"{e.code} {e.read()[:200].decode(errors='replace')}"}
    latency = round(time.monotonic() - start, 3)
    if systemone:
        scores = {name: a["noul"] for name, a in data["answers"].items()}
    else:
        scores = {a["name"]: a.get("probability") for a in data["answers"]}
    tokens = data.get("usage", {}).get("prompt_tokens")
    return {**job, "text": None, "scores": scores, "latency_s": latency, "prompt_tokens": tokens, "questions": len(asked)}


def main() -> None:
    spec = json.load(open(sys.argv[1]))
    rows = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    todo = jobs(rows)
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda j: decide(os.environ.get("MODEL", spec["model"]), spec["questions"], j), todo))
    with open(sys.argv[3], "w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    errors = sum(1 for r in results if "error" in r)
    print(f"{len(results)} calls, {errors} errors, to {sys.argv[3]}")


if __name__ == "__main__":
    main()
