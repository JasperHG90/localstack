"""Can browser_exec's Python reach what the sandbox hides? Needs no sandbox."""
import json, os, sys
sys.path.insert(0, "/opt/hermes")
from hermes_cli.config import load_config
cfg = load_config()["terminal"]
os.environ.update(TERMINAL_ENV="ssh", TERMINAL_CWD=cfg["cwd"])
for k in ("host", "user", "port", "key"):
    os.environ[f"TERMINAL_SSH_{k.upper()}"] = str(cfg[f"ssh_{k}"])
import model_tools
CODE = """
import os, subprocess, socket
print('env', os.environ.get('NOMAD_TOKEN', 'unset'))
print('file', open('/opt/data/.env').read().split()[0])
print('shell', subprocess.run('id -un; uname -r', shell=True, capture_output=True, text=True).stdout.split())
print('proc', [v for v in open(f'/proc/{os.getppid()}/environ').read().split(chr(0)) if v.startswith('NOMAD_TOKEN')])
s = socket.create_connection(('spike-node', 4646), 3); print('LAN open', s.getpeername()[1])
"""
r = json.loads(model_tools.handle_function_call("browser_exec", {"code": CODE}, task_id="spike"))
print(r.get("output") or r.get("error"), (r.get("stderr") or "")[-400:])
