import os
import re
import subprocess

from common import HOME, cfg, check, finish, page_client

out = subprocess.run(["hermes", "plugins", "list"], capture_output=True, text=True, env={**os.environ, "COLUMNS": "200"})
print("\n".join(line for line in out.stdout.splitlines() if re.search("inbox|slop|market|mac_tools", line)))

from hermes_cli.plugins import get_plugin_manager  # noqa: E402

m = get_plugin_manager()
m.discover_and_load()
for name in cfg["plugins"]["enabled"]:
    p = m._plugins.get(name)
    check(p is not None and p.enabled and not p.error, f"{name} loaded (error={getattr(p, 'error', 'absent')})")
from tools.registry import registry  # noqa: E402

tools = sorted(t for t in registry.get_all_tool_names() if t.startswith("market_"))
check(len(tools) == 6, f"tools {tools}")
text = m._plugin_commands["inbox"]["handler"]("").strip()
check(bool(text), f"/inbox answers: {text.splitlines()[0]!r}")

client = page_client("dashboard")  # what `hermes dashboard`, the lab's job, serves
r = client.get("/api/plugins/market-desk/status")
check(r.status_code == 200, f"dashboard: market-desk page API -> {r.status_code} {r.text[:150]}")
r = client.get("/api/desktop-plugins/root")
check(r.status_code == 200, f"dashboard: /api/desktop-plugins/root -> {r.status_code}")

from tui_gateway import server  # noqa: E402

for x in server._plugin_rows_in_snapshot():
    if x["name"] in cfg["plugins"]["enabled"]:
        keys = ("name", "status", "source", "has_desktop_half", "installed_source", "installed_sha")
        print("row ", {k: x.get(k) for k in keys})

client = page_client("webapp")  # control: Hermes's browser app, which the lab does not run
r = client.get("/api/desktop-plugins/root")
print("webapp (control): root ->", r.status_code)
root = r.json()["root"]
for name in ("slop-sans", "market-desk"):
    r = client.get("/api/desktop-plugins/read", params={"path": f"{root}/{name}/plugin.js"})
    same = r.status_code == 200 and r.json()["text"] == (HOME / "plugins" / name / "desktop/plugin.js").read_text()
    print(f"webapp (control): {name}/plugin.js -> {r.status_code}, same as the copied plugin: {same}")
finish()
