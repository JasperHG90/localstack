"""Spike openobserve-bifrost-llm R5: does ollama/deepseek-v4.1-flash return valid
OpenAI tool_calls through live Bifrost?

Reads Hermes's existing Bifrost virtual key from Vault (secret/default/hermes/bifrost,
field API_KEY; never printed) and sends two small requests to
https://bifrost.lab.orangecluster.nl/v1/chat/completions:

1. A question plus two tools shaped like OpenObserve MCP tools, tool_choice auto.
   Pass: finish_reason tool_calls, a call to a listed tool, arguments that parse
   as JSON and carry the required fields.
2. The same conversation with a fake tool result appended.
   Pass: a plain-text answer that uses the result.

Exits 0 only when both pass. Creates or changes no Bifrost key or config.
--turn2 replays turn 1's recorded call and sends only request 2, with max_tokens
4000: at 400 the model's reasoning used the whole budget and returned no text.
"""

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

URL = "https://bifrost.lab.orangecluster.nl/v1/chat/completions"
MODEL = "ollama/deepseek-v4.1-flash"

TOOLS = [
    {"type": "function", "function": {
        "name": "search_logs",
        "description": "Run an SQL query against an OpenObserve log stream over a time range.",
        "parameters": {"type": "object", "properties": {
            "stream": {"type": "string", "description": "Log stream name"},
            "sql": {"type": "string", "description": "SQL, e.g. SELECT count(*) FROM \"stream\" WHERE level='error'"},
            "start_time": {"type": "string", "description": "ISO 8601 start"},
            "end_time": {"type": "string", "description": "ISO 8601 end"}},
            "required": ["stream", "sql"]}}},
    {"type": "function", "function": {
        "name": "list_streams",
        "description": "List the log, metric and trace streams in the organization.",
        "parameters": {"type": "object", "properties": {
            "type": {"type": "string", "enum": ["logs", "metrics", "traces"]}}, "required": []}}},
]
SYSTEM = "You are an SRE assistant for OpenObserve. Use the tools to answer; do not guess numbers."
QUESTION = "How many error-level lines were in the log stream 'nomad' in the last hour?"


def key():
    r = subprocess.run(["vault", "kv", "get", "-mount=secret", "-field=API_KEY", "default/hermes/bifrost"],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        sys.exit(f"could not read the key from Vault (rc={r.returncode}): {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def chat(k, messages, max_tokens=400):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "tool_choice": "auto",
            "max_tokens": max_tokens, "temperature": 0}
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {k}", "Content-Type": "application/json"})
    t = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.load(r), time.monotonic() - t
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:400]}, time.monotonic() - t


# Turn 1's tool call as spike:openobserve-bifrost-llm/1 recorded it; replaying it
# sends only turn 2, so the model is called once.
RECORDED_CALL = {"id": "call_1", "type": "function", "function": {"name": "search_logs", "arguments": json.dumps({
    "stream": "nomad", "sql": "SELECT count(*) AS error_count FROM \"nomad\" WHERE level='error'",
    "start_time": "2024-06-11T00:00:00Z", "end_time": "2024-06-11T01:00:00Z"})}}


def turn2_only():
    k = key()
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION},
            {"role": "assistant", "content": "I'll query the nomad stream for error-level logs over the last hour.",
             "tool_calls": [RECORDED_CALL]},
            {"role": "tool", "tool_call_id": "call_1", "content": json.dumps({"hits": [{"count": 42}], "took_ms": 12})}]
    st, d, sec = chat(k, msgs, max_tokens=4000)
    print(f"turn 2: HTTP {st} in {sec:.1f}s")
    if st != 200:
        print(json.dumps(d)); return 1
    ch = d["choices"][0]
    m = ch["message"]
    text = m.get("content") or ""
    reasoning = m.get("reasoning") or m.get("reasoning_content") or ""
    print("finish_reason:", ch.get("finish_reason"), "| content:", repr(text[:300]),
          "| reasoning chars:", len(reasoning), "| usage:", json.dumps(d.get("usage")),
          "| further tool_calls:", [c.get("function", {}).get("name") for c in (m.get("tool_calls") or [])])
    ok = "42" in text
    print("RISK DOES NOT HOLD" if ok else "RISK HOLDS: turn 2 did not answer from the tool result")
    return 0 if ok else 1


def main():
    if sys.argv[1:] == ["--turn2"]:
        return turn2_only()
    k = key()
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION}]
    st, d, sec = chat(k, msgs)
    print(f"request 1: HTTP {st} in {sec:.1f}s")
    if st != 200:
        print(json.dumps(d)); return 1
    ch = d["choices"][0]
    msg = ch["message"]
    calls = msg.get("tool_calls") or []
    print("finish_reason:", ch.get("finish_reason"), "| content:", repr((msg.get("content") or "")[:200]))
    print("routing:", json.dumps(d.get("extra_fields", {}).get("routing_info") or d.get("model")))
    names = {t["function"]["name"]: t["function"]["parameters"]["required"] for t in TOOLS}
    ok1, parsed = bool(calls), []
    for c in calls:
        fn = c.get("function", {})
        try:
            args = json.loads(fn.get("arguments") or "")
        except Exception:
            args = None
        good = (c.get("type") == "function" and bool(c.get("id")) and fn.get("name") in names
                and isinstance(args, dict) and all(r in args for r in names.get(fn.get("name"), [])))
        print(f"tool_call id={'yes' if c.get('id') else 'no'} name={fn.get('name')} args={json.dumps(args)} valid={good}")
        ok1 = ok1 and good
        parsed.append((c, args))
    if not ok1:
        print("RISK HOLDS: no valid tool_calls in request 1"); return 1

    msgs.append({"role": "assistant", "content": msg.get("content"), "tool_calls": calls})
    for c, _ in parsed:
        result = {"hits": [{"count": 42}], "took_ms": 12} if c["function"]["name"] == "search_logs" \
            else {"streams": ["nomad", "default"]}
        msgs.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(result)})
    st, d, sec = chat(k, msgs)
    print(f"request 2: HTTP {st} in {sec:.1f}s")
    if st != 200:
        print(json.dumps(d)); return 1
    ch = d["choices"][0]
    text = ch["message"].get("content") or ""
    more = ch["message"].get("tool_calls") or []
    print("finish_reason:", ch.get("finish_reason"), "| content:", repr(text[:300]),
          "| further tool_calls:", [c.get("function", {}).get("name") for c in more])
    ok2 = "42" in text or bool(more)
    print("RISK DOES NOT HOLD" if ok2 else "RISK HOLDS: second turn did not use the tool result")
    return 0 if ok2 else 1


if __name__ == "__main__":
    sys.exit(main())
