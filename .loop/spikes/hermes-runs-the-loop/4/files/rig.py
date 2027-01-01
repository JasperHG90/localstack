"""The real Hermes gateway on a stand-in Telegram, with a scripted model and our settings.

Hermes's own end-to-end harness starts `hermes gateway run` in a throwaway home. The Telegram adapter,
the gateway, the agent loop and the MCP client are real. Telegram's servers, the model and loopctl are not:
asking_server.py stands in for loopctl, which never runs here. Nothing leaves this machine.
"""

import hashlib
import hmac
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

SCRATCH = Path(__file__).resolve().parent
HERMES = Path((SCRATCH / "hdir").read_text().strip())
sys.path.insert(0, str(HERMES / "src"))

import hermes_yaml as yaml  # noqa: E402
from tests.e2e.core.platforms._drv_telegram import TelegramDriver  # noqa: E402
from tests.e2e.core.platforms._helpers import Director, GatewayUnderTest  # noqa: E402
from tests.fakes.fake_llm_provider import FakeLLMServer, Text, ToolCall  # noqa: E402

OURS = Path.cwd() / "deployments/applications/services/hermes"
PLUGIN = SCRATCH.parent / "h441/src/plugin"
SECRET = "not-a-secret"
ASK, CHANGE, STAMP = (f"mcp__loopctl__{name}" for name in ("eval_sign", "config_update", "gate_stamp"))

# Hermes refuses a home folder that others can write.
os.umask(0o022)


def our_config():
    """Our config.yaml with each template value replaced by a number."""
    text = (OURS / "config.yaml").read_text()
    return yaml.safe_load(re.sub(r"\$+\{[^}]*\}|\{\{[^}]*\}\}", "1", text))


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Model(Director):
    """The scripted model. It also knows which tools a request offered, and what a tool answered."""

    def offered(self, token):
        requests = self.requests.get(token) or [{}]
        return {tool["function"]["name"] for tool in requests[0].get("tools") or []}

    def said(self, token):
        for request in reversed(self.requests.get(token) or []):
            for message in reversed(request["messages"]):
                if message.get("role") == "tool":
                    return self._text(message)
        return ""


class Rig:
    def __init__(self, name, change=None, *, bypass, clarify=5, server=None):
        (HERMES / "runs").mkdir(exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=HERMES / "runs"))
        self.log = self.root / "asked.jsonl"
        self.log.touch()
        self.work = self.root / "work"
        self.work.mkdir()
        self.telegram, self.model = TelegramDriver(), Model()
        self.telegram.start()
        self.llm = FakeLLMServer(self.model)
        self.llm.start()
        self.webhook, self.a2a = port(), port()
        ours = our_config()

        def stub(which):
            return {"command": sys.executable, "args": [str(SCRATCH / "asking_server.py"), str(self.log), which]}

        loop = {**stub("loopctl"), "protocol": "legacy", "timeout": 7200, "elicitation": {"timeout": 7000}}
        loop.update(server or {})
        config = {
            **self.telegram.gateway_config(),
            # `timeout` is only there to shorten the wait for an approval.
            "approvals": {**(ours["approvals"] if bypass else {}), "timeout": 8},
            "timeouts": ours["timeouts"],
            "security": ours["security"],
            "platform_toolsets": ours["platform_toolsets"],
            "plugins": {
                "enabled": ["mac_tools_guard", "loop-harness"],
                "disabled": ours["plugins"]["disabled"],
                "auto_apply": False,
                "auto_update_check_hours": 0,
            },
            "agent": {"disabled_toolsets": ours["agent"]["disabled_toolsets"], "clarify_timeout": clarify},
            "terminal": {"backend": "local", "cwd": str(self.work)},
            "cron": ours["cron"],
            "mcp_servers": {"loopctl": {k: v for k, v in loop.items() if v is not None}, "mac": stub("mac"), "github": stub("github")},
        }
        route = {"secret": SECRET, "signature": "github", "deliver": "log", "prompt": "{text}"}
        config["platforms"]["a2a"] = {"enabled": True}
        config["platforms"]["webhook"] = {
            "enabled": True,
            "extra": {
                "host": "127.0.0.1",
                "port": self.webhook,
                "routes": {"named": {**route, "toolsets": ["loopctl", "mac"]}, "triage": {**route, "toolsets": ["github"]}, "loose": {**route, "toolsets": ["file"]}},
            },
        }
        config["platform_toolsets"]["telegram"] = [*ours["platform_toolsets"]["telegram"], "loopctl"]
        if change:
            change(config)
        home = self.root / "home/.hermes"
        shutil.copytree(PLUGIN, home / "loop-harness", ignore=shutil.ignore_patterns("hooks"))
        guard = home / "plugins/mac_tools_guard"
        guard.mkdir(parents=True)
        shutil.copy(OURS / "mac_tools_guard.py", guard / "__init__.py")
        shutil.copy(OURS / "mac_tools_guard.yaml", guard / "plugin.yaml")
        (home / "plugins/loop-harness").symlink_to("../loop-harness/hermes")
        env = {
            **self.telegram.gateway_env(),
            "A2A_PORT": str(self.a2a),
            "A2A_PEER_TOKENS": f"peer:{SECRET}",
            "A2A_HOST": "127.0.0.1",
            "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        }
        if bypass:
            env["HERMES_YOLO_MODE"] = "true"
        self.gateway = GatewayUnderTest(
            self.root, llm_base_url=self.llm.base_url, config=config, env=env, ready=self.telegram.connected
        )
        # The harness puts approvals of its own in the file. Ours take their place, or none at all.
        path = home / "config.yaml"
        written = yaml.safe_load(path.read_text())
        written["approvals"] = config["approvals"]
        path.write_text(yaml.safe_dump(written, sort_keys=False))

    def __enter__(self):
        try:
            self.gateway.start()
            self.until(lambda: sum(row["event"] == "started" for row in self.rows()) >= 3, 40)
            time.sleep(1)
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.gateway.stop(20)
        self.llm.stop()
        self.telegram.stop()
        if not os.environ.get("KEEP"):
            shutil.rmtree(self.root, ignore_errors=True)

    def until(self, check, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if found := check():
                return found
            time.sleep(0.1)
        return check()

    def rows(self, tag=None):
        rows = [json.loads(line) for line in self.log.read_text().splitlines()]
        return [row for row in rows if tag is None or row.get("tag") == tag]

    def outcome(self, tag, seconds=30):
        """What the server did with the answer: APPROVED, refused or stamped."""
        ends = ("APPROVED", "refused", "stamped")
        found = self.until(lambda: [row for row in self.rows(tag) if row["event"] in ends], seconds)
        return found[0] if found else {"event": "nothing", "action": "nothing"}

    def script(self, tag, tool=ASK, args=None):
        self.model.script(tag, ToolCall(tool, {"tag": tag, **(args or {})}), Text(f"done {tag}"))

    def questions(self, tag, chat="111"):
        return [call for call in self.telegram.sends(chat) if f"[{tag}]" in json.dumps(call.params)]

    def buttons(self, tag, seconds=25):
        """The buttons under the question about this tag."""

        def find():
            ids = {(call.response or {}).get("message_id") for call in self.questions(tag)}
            return [button for button in self.telegram.buttons("111") if button["message_id"] in ids]

        return self.until(find, seconds)

    def chat(self, tag):
        self.telegram.dm(f"please [in:{tag}]")

    def finished(self, tag, seconds=30):
        return self.until(lambda: len(self.model.requests.get(tag) or []) >= 2, seconds)

    def post_webhook(self, route, tag):
        body = json.dumps({"text": f"please [in:{tag}]"}).encode()
        sign = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
        headers = {"X-Hub-Signature-256": sign, "X-GitHub-Event": "issues", "X-GitHub-Delivery": tag}
        return post(f"http://127.0.0.1:{self.webhook}/webhooks/{route}", body, headers)

    def post_a2a(self, text, context=""):
        part = {"role": "user", "messageId": os.urandom(6).hex(), "parts": [{"kind": "text", "text": text}]}
        if context:
            part["contextId"] = context
        call = {"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {"message": part}}
        return post(f"http://127.0.0.1:{self.a2a}/", json.dumps(call).encode(), {"Authorization": f"Bearer {SECRET}"})


def post(url, body, headers):
    request = urllib.request.Request(url, body, {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=40) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


class Checks:
    def __init__(self):
        self.failed = 0

    def __call__(self, name, good, shown=""):
        self.failed += not good
        print(f"{'ok  ' if good else 'FAIL'} {name}{f': {shown}' if shown != '' else ''}", flush=True)
