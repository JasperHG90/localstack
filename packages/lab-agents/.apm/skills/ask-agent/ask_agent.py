"""Send one of the lab's agents a message over A2A and print its reply as JSON."""

import argparse
import http.client
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any

GATEWAY = "https://agentgateway.lab.orangecluster.nl"
AGENTS = ("hermes", "cluster-maintainer", "cluster-diagnostician")
VAULT = "https://vault.lab.orangecluster.nl"
# Above the agents' own limit of 570 s, so the agent answers first.
TIMEOUT_SECONDS = 590
ANSWERED = ("TASK_STATE_COMPLETED", "TASK_STATE_INPUT_REQUIRED")


def run(command: list[str], **env: str) -> str:
    try:
        done = subprocess.run(
            command, env={**os.environ, **env}, capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        sys.exit(f"{command[0]} is not installed")
    if done.returncode != 0 or not done.stdout.strip():
        sys.exit(f"{command[0]} gave no token: {done.stderr.strip()}")
    return done.stdout.strip()


def gateway_token() -> str:
    login = run(["localstack", "token", "vault"])
    path = "identity/oidc/token/agentgateway-operator"
    return run(["vault", "read", f"-address={VAULT}", "-field=token", path], VAULT_TOKEN=login)


def send(agent: str, text: str, context: str, token: str) -> dict[str, Any]:
    message = {
        "messageId": str(uuid.uuid4()),
        "contextId": context,
        "role": "ROLE_USER",
        "parts": [{"text": text}],
    }
    call = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}
    request = urllib.request.Request(
        f"{GATEWAY}/a2a/{agent}",
        json.dumps(call).encode(),
        {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "A2A-Version": "1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            answer: dict[str, Any] = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError as error:
        sys.exit(f"cannot reach {request.full_url}: {error.reason}")
    except (TimeoutError, ConnectionError, http.client.HTTPException, ValueError) as error:
        sys.exit(f"reply lost ({error!r}). {agent} may still be working, in contextId {context}")
    if "error" in answer:
        sys.exit(f"{agent} refused the message: {answer['error']}")
    task: dict[str, Any] = answer["result"]["task"]
    return task


def reply(task: dict[str, Any]) -> str:
    """The artifacts, or the status message of a task that stopped without one."""
    holders = task.get("artifacts") or [task["status"].get("message", {})]
    return "\n".join(
        part["text"] for holder in holders for part in holder.get("parts", []) if "text" in part
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", choices=AGENTS)
    parser.add_argument("--context", help="contextId of the conversation to continue")
    arguments = parser.parse_args()
    text = sys.stdin.read().strip()
    if not text:
        sys.exit("write the message on standard input")
    # Chosen here, so that the conversation can be found again when the reply is lost.
    context = arguments.context or f"ctx-{uuid.uuid4().hex[:16]}"
    task = send(arguments.agent, text, context, gateway_token())
    state, answer = task["status"]["state"], reply(task)
    shown = {"contextId": task["contextId"], "state": state, "reply": answer}
    print(json.dumps(shown, indent=2, ensure_ascii=False))
    if state not in ANSWERED:
        sys.exit(f"{arguments.agent} did not finish the task")
    if not answer:
        sys.exit(f"{arguments.agent} returned no reply")


if __name__ == "__main__":
    main()
