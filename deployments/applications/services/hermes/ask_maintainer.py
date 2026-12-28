"""One tool: ask the cluster maintainer for its last report, or start its work, over A2A.

Like ask_diagnostician.py it has a single address, Hermes's token sidecar. The model
picks a request and writes no text, because what the maintainer files is public.
"""

import json
import re
import urllib.error
import urllib.request
import uuid

URL = "http://127.0.0.1:${llm_proxy_port}/a2a/cluster-maintainer"
# The work itself takes longer. Its result comes as a report.
SECONDS = 90

SCHEMA = {
    "name": "ask_maintainer",
    "description": (
        "Ask the cluster maintainer agent, over A2A. It proposes updates of the homelab's public "
        "repository. `report` returns its last report and whether it is working now. `check` "
        "starts a check of everything for updates, and `update` the update of one component. "
        "Start work only when the operator asks for it. Both return at once, and the result "
        "comes later as a report in the operator's Telegram chat. The answer says whether work "
        "started. For what is wrong in the cluster, use ask_diagnostician."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "request": {"type": "string", "enum": ["report", "check", "update"]},
            "component": {
                "type": "string",
                "description": "For `update` only: the component's name, such as alloy.",
            },
        },
        "required": ["request"],
    },
}


def ask(args: dict, **_: object) -> str:
    text = args.get("request")
    if text not in ("report", "check", "update"):
        return json.dumps({"error": "request must be report, check or update"})
    if text == "update":
        component = str(args.get("component") or "")
        if not re.fullmatch(r"[a-z0-9-]{1,40}", component):
            return json.dumps({"error": "update needs the name of one component, such as alloy"})
        text = f"update {component}"
    message = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}]}
    call = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}
    request = urllib.request.Request(
        URL,
        json.dumps(call).encode(),
        {"Content-Type": "application/json", "A2A-Version": "1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=SECONDS) as response:
            reply = json.load(response)
        if "error" in reply:
            return json.dumps({"error": f"the maintainer refused: {reply['error']}"})
        task = reply["result"]["task"]
    except urllib.error.HTTPError as error:
        down = " Its board or program is down." if error.code == 503 else ""
        return json.dumps({"error": f"the maintainer answered HTTP {error.code}.{down}"})
    except (OSError, ValueError, KeyError, TypeError) as error:
        return json.dumps({"error": f"no answer from the maintainer: {error!r}"})
    parts = [p for a in task.get("artifacts", []) for p in a["parts"]]
    parts = parts or task["status"].get("message", {}).get("parts", [])
    answer = "".join(part["text"] for part in parts)
    return json.dumps({"state": task["status"]["state"], "answer": answer})


def register(ctx) -> None:
    ctx.register_tool(name="ask_maintainer", toolset="maintainer", schema=SCHEMA, handler=ask)
