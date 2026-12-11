"""Spike openobserve-bifrost-llm R5, loop: does ollama/deepseek-v4.1-flash, through
live Bifrost, finish an OpenAI tool loop with a text answer that uses the tool result?

Reads Hermes's existing Bifrost virtual key from Vault (secret/default/hermes/bifrost,
field API_KEY; never printed). The system prompt gives the current UTC time. Each
tool call gets an OpenObserve-shaped search result (error_count 42) over the time
range the model asked for. At most 3 requests; stops at the first text answer.

Exits 0 only when the loop ends with text that contains 42. Creates or changes no
Bifrost key or config.
"""

import datetime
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
QUESTION = "How many error-level lines were in the log stream 'nomad' in the last hour?"



NOW = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
SYSTEM = (f"You are an SRE assistant for OpenObserve. The current time is {NOW.isoformat()}. "
          "Use the tools to answer; do not guess numbers. Answer in one sentence once you have the data.")


def key():
    r = subprocess.run(["vault", "kv", "get", "-mount=secret", "-field=API_KEY", "default/hermes/bifrost"],
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        sys.exit(f"could not read the key from Vault (rc={r.returncode}): {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def chat(k, messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "tool_choice": "auto",
            "max_tokens": 4000, "temperature": 0}
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {k}", "Content-Type": "application/json"})
    t = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.load(r), time.monotonic() - t
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:400]}, time.monotonic() - t


def tool_result(name, args):
    if name == "search_logs":
        start = args.get("start_time") or (NOW - datetime.timedelta(hours=1)).isoformat()
        end = args.get("end_time") or NOW.isoformat()
        return {"took": 14, "hits": [{"error_count": 42}], "total": 1, "from": 0, "size": 1,
                "scan_size": 3, "scan_records": 18234, "query": {"stream": args.get("stream"),
                "sql": args.get("sql"), "start_time": start, "end_time": end}}
    return {"streams": [{"name": "nomad", "stream_type": "logs"}, {"name": "default", "stream_type": "logs"}]}


def main():
    k = key()
    print("now:", NOW.isoformat())
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION}]
    for turn in (1, 2, 3):
        st, d, sec = chat(k, msgs)
        print(f"request {turn}: HTTP {st} in {sec:.1f}s")
        if st != 200:
            print(json.dumps(d)); return 1
        ch = d["choices"][0]
        m = ch["message"]
        calls = m.get("tool_calls") or []
        text = m.get("content") or ""
        print("  finish_reason:", ch.get("finish_reason"), "| completion_tokens:",
              (d.get("usage") or {}).get("completion_tokens"), "| content:", repr(text[:300]))
        if not calls:
            ok = "42" in text
            print("RISK DOES NOT HOLD: text answer uses the result" if ok
                  else "RISK HOLDS: text answer does not use the result")
            return 0 if ok else 1
        msgs.append({"role": "assistant", "content": m.get("content"), "tool_calls": calls})
        for c in calls:
            fn = c.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "")
            except Exception:
                args = None
            print(f"  tool_call name={fn.get('name')} args={json.dumps(args)}")
            if not isinstance(args, dict):
                print("RISK HOLDS: arguments are not a JSON object"); return 1
            msgs.append({"role": "tool", "tool_call_id": c.get("id"),
                         "content": json.dumps(tool_result(fn.get("name"), args))})
    print("RISK HOLDS: no text answer within 3 requests")
    return 1


if __name__ == "__main__":
    sys.exit(main())
