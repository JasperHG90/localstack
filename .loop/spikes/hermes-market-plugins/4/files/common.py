"""The lab's config.yaml in the scratch home, with the three plugins on."""

import os
import re
import sys
from pathlib import Path

import hermes_yaml as yaml

HOME = Path(os.environ["HERMES_HOME"])
assert "spike-market" in str(HOME)
raw = (HOME.parent / "lab-config.yaml").read_text()
cfg = yaml.safe_load(re.sub(r"\$+\{[^}]*\}|\{\{.*?\}\}", "1", raw))
# Parts that reach other machines or need the real home. None of them decides on plugins.
for key in ("mcp_servers", "memory", "skills", "telegram", "stt", "tts", "gateway", "terminal"):
    cfg.pop(key, None)
cfg["plugins"]["enabled"] = ["mac_tools_guard", "inbox", "market-desk"]
if not sys.argv[0].endswith("remote_r4.py"):
    cfg["plugins"]["enabled"].append("slop-sans")
(HOME / "config.yaml").write_text(yaml.safe_dump(cfg))
print("plugins:", cfg["plugins"], "security:", cfg["security"])
failed = []


def check(ok, what):
    print("ok  " if ok else "FAIL", what)
    if not ok:
        failed.append(what)


def finish(workers=()):
    print("RESULT:", "the risk holds: " + "; ".join(failed) if failed else "the risk does not hold")
    sys.stdout.flush()
    for worker in workers:
        worker.proc.kill()
    os._exit(bool(failed))


def page_client(surface):
    from hermes_cli import web_server
    from starlette.testclient import TestClient

    state = web_server.app.state
    state.auth_required, state.bound_host, state.ui_surface = False, None, surface
    client = TestClient(web_server.app)
    client.headers[web_server._SESSION_HEADER_NAME] = web_server._SESSION_TOKEN
    return client
