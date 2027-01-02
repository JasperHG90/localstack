#!/usr/bin/python3 -I
"""Stands in for loopctl, only inside the stand-in sandbox. It logs on which machine each gate ran,
refuses `git commit`, and serves two tools over MCP. No loopctl code runs in this spike."""
import json, os, sys

home = os.environ["HOME"]


def log(**row):
    with open(f"{home}/loopctl.jsonl", "a") as f:
        f.write(json.dumps({"host": os.uname().nodename, **row}) + "\n")


if sys.argv[1] == "hook":
    sent = json.loads(sys.stdin.read() or "{}")
    command = (sent.get("tool_input") or {}).get("command", "")
    log(entry=sys.argv[2], command=command, file=(sent.get("tool_input") or {}).get("file_path"), session=sent.get("session_id"))
    if sys.argv[2] == "pre-commit-gate" and "git commit" in command:
        sys.exit(print("stand-in gate: no green stamp", file=sys.stderr) or 2)
elif sys.argv[1] == "mcp":
    for line in sys.stdin:
        ask = json.loads(line)
        if "id" not in ask:
            continue
        kind, result = ask.get("method"), {}
        if kind == "initialize":
            result = {"protocolVersion": ask["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "loopctl", "version": "0"}}
        elif kind == "tools/list":
            shape = {"type": "object", "properties": {"repository": {"type": "string"}, "slug": {"type": "string"}}}
            result = {"tools": [{"name": n, "description": n, "inputSchema": shape} for n in ("review_verdict", "delegate_grant")]}
        elif kind == "tools/call":
            log(mcp=ask["params"]["name"])
            result = {"content": [{"type": "text", "text": f"stand-in loopctl ran {ask['params']['name']} on {os.uname().nodename}"}]}
        print(json.dumps({"jsonrpc": "2.0", "id": ask["id"], "result": result}), flush=True)
