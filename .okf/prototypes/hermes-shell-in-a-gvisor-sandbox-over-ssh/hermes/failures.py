"""What Hermes sees when the sandbox runs out of memory, hits pids_limit or restarts."""
import json, os, sys, time
sys.path.insert(0, "/opt/hermes")
from hermes_cli.config import load_config
cfg = load_config()["terminal"]
os.environ.update(TERMINAL_ENV="ssh", TERMINAL_CWD=cfg["cwd"])
for k in ("host", "user", "port", "key"):
    os.environ[f"TERMINAL_SSH_{k.upper()}"] = str(cfg[f"ssh_{k}"])
import model_tools
def sh(cmd, **kw):
    t = time.time()
    r = json.loads(model_tools.handle_function_call("terminal", dict(command=cmd, **kw), task_id="spike"))
    return f"{time.time()-t:.1f}s exit={r.get('exit_code')} {(r.get('output') or '').strip()[-160:]!r} {str(r.get('error') or '')[:200]}"
def recover(label):
    t = time.time()
    while time.time() - t < 300:
        r = sh("cat ~/marker 2>/dev/null || echo marker-gone", timeout=20)
        if "marker" in r and "exit=0" in r:
            return print(f"{label}: shell back after {time.time()-t:.1f}s: {r}", flush=True)
        print(f"{label}: {r}", flush=True); time.sleep(2)
    print(f"{label}: NOT back in 300s", flush=True)
print("marker", sh("echo marker-kept > ~/marker; cat ~/marker"), flush=True)
print("600 sleeps", sh("python3 -c 'import subprocess as s; p=[s.Popen([\"sleep\",\"8\"]) for _ in range(600)]; print(len(p))' 2>&1 | tail -1", timeout=60), flush=True)
recover("after 600 sleeps")
print("allocate 3 GB", sh("python3 -c 'x=b\"a\"*3_000_000_000; print(len(x))'", timeout=30), flush=True)
recover("after out of memory")
