import json
import platform
import re
import subprocess
import sys
import time

from common import HOME, check, finish

print(platform.machine(), "macOS", platform.mac_ver()[0])
from hermes_cli.plugins import get_plugin_manager  # noqa: E402

m = get_plugin_manager()
m.discover_and_load()
desk = sys.modules[m._plugins["market-desk"].module.__name__ + ".desk"]
from pm import ensure_project_environment  # noqa: E402

try:
    ensure_project_environment("control", desk.RUNTIME, root=HOME / "environments/control", explicit=False)
    check(False, "control: a build that is not explicit was allowed")
except Exception as error:  # noqa: BLE001
    check(True, f"control: a build that is not explicit is refused: {str(error)[:200]}")


def setup():
    start = time.time()
    run = subprocess.run(["hermes", "market-desk", "setup"], capture_output=True, text=True)
    print(f"setup: exit {run.returncode}, {time.time() - start:.1f} s\n{re.sub(r"[^ ]+@[^ ]+", "ADDRESS", run.stdout)[-600:]}\n{run.stderr[-800:]}")
    return run.returncode


check(setup() == 0 and desk.python() is not None, "environment built")
subprocess.run("du -sh environments tools cache .cache . 2>/dev/null", shell=True, cwd=HOME)
check(setup() == 0, "a second setup")
from tools import calls  # noqa: E402


def call(name, **args):
    start = time.time()
    got = json.loads(calls.handle_function_call(name, args))
    print(f"{name} {args}: {time.time() - start:.1f} s {re.sub(r"[^ ]+@[^ ]+", "ADDRESS", json.dumps(got))[:420]}")
    return got


got = call("market_data", symbols=["AAPL"], include=["prices"])
check(bool(got.get("prices")) and got["prices"][0]["last_close"] > 0, "a price")
call("market_data", symbols=["AAPL"], include=["filings"])
for worker in desk._workers.values():
    rss = subprocess.run(["ps", "-o", "rss=", "-p", str(worker.proc.pid)], capture_output=True, text=True).stdout
    print("worker memory, KB:", rss.strip())
finish(desk._workers.values())
