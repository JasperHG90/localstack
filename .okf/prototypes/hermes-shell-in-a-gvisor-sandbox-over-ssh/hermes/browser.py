"""Which machine browser_exec's Chromium runs on while terminal.backend is ssh."""
import json, os, subprocess, sys
sys.path.insert(0, "/opt/hermes")
from hermes_cli.config import load_config
cfg = load_config()["terminal"]
os.environ.update(TERMINAL_ENV=cfg["backend"], TERMINAL_CWD=cfg["cwd"])
for k in ("host", "user", "port", "key"):
    os.environ[f"TERMINAL_SSH_{k.upper()}"] = str(cfg[f"ssh_{k}"])
import model_tools
call = lambda n, **a: json.loads(model_tools.handle_function_call(n, a, task_id="spike"))
mem = lambda: int(open("/sys/fs/cgroup/memory.current").read()) // 1048576
before = mem()
r = call("browser_exec", code="new_tab('https://example.com')\nwait_for_load()\nprint(page_info())\nimport platform; print('kernel', platform.release())")
print("browser_exec:", json.dumps(r)[:600])
n = subprocess.run("ps ax -o comm | grep -ciE 'chrom|headless'", shell=True, capture_output=True, text=True).stdout.strip()
print("chromium processes beside Hermes:", n, "| Hermes container MiB", before, "to", mem())
print("chromium processes in the shell's machine:", call("terminal", command="ps ax -o comm | grep -ciE 'chrom|headless'").get("output"))
