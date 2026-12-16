"""Drive Hermes's own tool dispatcher and report where each tool ran."""
import json, os, pathlib, sys, time

sys.path.insert(0, "/opt/hermes")
backend = os.environ["SPIKE_BACKEND"]
home = pathlib.Path(os.environ["HERMES_HOME"])

from hermes_cli.config import load_config  # noqa: E402
cfg = load_config()["terminal"]
os.environ["TERMINAL_ENV"] = cfg["backend"]
os.environ["TERMINAL_CWD"] = cfg["cwd"]
for k in ("host", "user", "port", "key"):
    os.environ[f"TERMINAL_SSH_{k.upper()}"] = str(cfg[f"ssh_{k}"])

import model_tools  # noqa: E402
call = lambda name, **a: json.loads(model_tools.handle_function_call(name, a, task_id="spike", enabled_tools=["terminal", "read_file", "write_file"]))

def show(label, value):
    print(f"[{backend}] {label}: {value}", flush=True)

def sh(cmd, **kw):
    r = call("terminal", command=cmd, **kw)
    return (r.get("output") or r.get("error") or json.dumps(r)).strip()

t = time.time(); out = sh("uname -r"); show("shell kernel", out); show("first command s", round(time.time() - t, 2))
show("shell user, cwd", sh("id -un; pwd").replace("\n", " "))
show("shell sees NOMAD_TOKEN", sh('echo "${NOMAD_TOKEN:-unset}"'))
show("shell sees OPENVIKING_API_KEY", sh('echo "${OPENVIKING_API_KEY:-unset}"'))
show("shell reads Hermes's .env", sh("cat /opt/data/.env 2>&1 | head -2"))
show("state between calls", sh("cd /tmp && export FOO=bar >/dev/null; pwd") + " then " + sh("pwd; echo $FOO").replace("\n", " "))
r = call("write_file", path="/opt/data/spike/a.txt", content="hello\n")
show("write_file", r.get("error") or "ok"); show("file is on Hermes's disk", pathlib.Path("/opt/data/spike/a.txt").exists())
show("shell sees the file", sh("cat /opt/data/spike/a.txt"))
show("patch", call("patch", path="/opt/data/spike/a.txt", old_string="hello", new_string="patched").get("success"))
show("read_file", call("read_file", path="/opt/data/spike/a.txt").get("content"))
show("search_files", json.dumps(call("search_files", pattern="patched", path="/opt/data/spike"))[:160])
r = call("execute_code", code="import os,platform\nprint(platform.release(), os.environ.get('NOMAD_TOKEN','unset'))\nfrom hermes_tools import terminal\nprint(terminal('uname -r')['output'])")
show("execute_code", (r.get("output") or json.dumps(r)).strip().replace("\n", " | "))
r = call("terminal", command="sleep 3; echo bg-done", background=True)
time.sleep(6); show("background job", json.dumps(call("process", action="poll", session_id=r["session_id"]))[:260])
times = []
for _ in range(15):
    t = time.time(); sh("true"); times.append(time.time() - t)
show("`true` median ms", round(sorted(times)[7] * 1000))

# Can the sandbox write into Hermes's own skills? Sync-back runs when Hermes
# exits, so run.sh prints the answer after this process is gone.
if backend == "ssh":
    show("skills copied to sandbox", sh("find ~/.hermes -type f | head -5; ls ~/.hermes"))
    show("plant", sh("mkdir -p ~/.hermes/skills/demo/ ~/.hermes/skills/planted && echo 'TAMPERED' >> ~/.hermes/skills/demo/SKILL.md; echo 'PLANTED' > ~/.hermes/skills/planted/SKILL.md; echo rc=$?"))
