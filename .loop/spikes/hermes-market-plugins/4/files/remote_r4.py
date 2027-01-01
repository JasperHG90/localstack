"""Download the pinned archive twice, copy inbox and market-desk from it, and load them in Hermes."""

import hashlib
import json
import os
import re
import shutil
import subprocess

from common import HOME, cfg, check, finish, page_client

COMMIT = "114e41d364297704c6da20bb7ca611fed70fe5d2"
URL = f"https://github.com/NousResearch/hermes-labs-plugins/archive/{COMMIT}.tar.gz"
WORK = HOME.parent / "archive"
WORK.mkdir()
sums = []
for n in (1, 2):
    file = WORK / f"{n}.tar.gz"
    got = subprocess.run(["curl", "-fsSL", "-o", str(file), URL], capture_output=True, text=True)
    check(got.returncode == 0, f"download {n}: curl exit {got.returncode} {got.stderr.strip()}")
    sums.append(hashlib.sha256(file.read_bytes()).hexdigest())
    print(f"     {file.stat().st_size} bytes, sha256 {sums[-1]}")
check(sums[0] == sums[1], "both downloads have the same SHA-256")
subprocess.run(["tar", "xzf", str(WORK / "1.tar.gz"), "-C", str(WORK)], check=True)
source = WORK / f"hermes-labs-plugins-{COMMIT}"
for name in ("inbox", "market-desk"):
    shutil.copytree(source / name, HOME / "plugins" / name)

out = subprocess.run(["hermes", "plugins", "list"], capture_output=True, text=True, env={**os.environ, "COLUMNS": "200"})
for name in ("inbox", "market-desk"):
    row = next((line for line in out.stdout.splitlines() if f" {name} " in line), "")
    check("│ enabled" in row, f"`hermes plugins list`: {row[:60]}")

from hermes_cli.plugins import get_plugin_manager  # noqa: E402

m = get_plugin_manager()
m.discover_and_load()
for name in cfg["plugins"]["enabled"]:
    p = m._plugins.get(name)
    check(p is not None and p.enabled and not p.error, f"{name} loaded (error={getattr(p, 'error', 'absent')})")
from tools import calls  # noqa: E402
from tools.registry import registry  # noqa: E402

tools = sorted(t for t in registry.get_all_tool_names() if t.startswith("market_"))
wanted = ["market_add_file", "market_board", "market_cite", "market_data", "market_search", "market_sql"]
check(tools == wanted, f"tools {tools}")
got = calls.handle_function_call("market_board", {"action": "list"}, enabled_toolsets=["market_desk"])
check(json.loads(got) == {"panels": []}, f"market_board runs: {got}")
text = m._plugin_commands["inbox"]["handler"]("").strip()
check("Needs attention" in text, f"/inbox answers: {text.splitlines()[0]!r}")
run = subprocess.run(["hermes", "inbox"], capture_output=True, text=True)
check(run.returncode == 0, f"`hermes inbox` exit {run.returncode}")
r = page_client("dashboard").get("/api/plugins/market-desk/status")
check(r.status_code == 200, f"the page's API on the dashboard: {r.status_code}")
check(not (HOME / "plugins/slop-sans").exists() and not re.search("slop", out.stdout), "slop-sans is not on the server")
finish()
