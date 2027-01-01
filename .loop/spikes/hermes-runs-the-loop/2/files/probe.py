"""Drive loopctl 4.4.1's own Hermes plugin over real ssh into the sandbox image under gVisor.

Needs prepare.py's images (spike-r1:compiled, spike-r1:nocompile) and plugin in /tmp/spike-r1.
Exit 0 only when every check holds. Limits set before the run: a warm median of 3 s in each
folder, and 12.5 s (half the plugin's 25 s) for the worst call, cold and 4-at-once included.
"""
import atexit, base64, concurrent.futures, importlib.util, json, logging, os, pathlib, select
import shutil, signal, statistics, subprocess, sys, time, types

VARIANTS = sys.argv[1:] or ["compiled"]
ROOT = pathlib.Path("/tmp/spike-r1")
WORK = ROOT / "work"
NAME, VOLUME, PORT = "spike-r1", "spike_r1_data", 32222
PLACES = {"outside": "/opt/data", "no-loop": "/opt/data/click", "loop": "/opt/data/localstack"}
MEDIAN_MAX, WORST_MAX = 3.0, 12.5
failed = []


def check(name, ok, note=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name}{': ' + note if note else ''}")
    if not ok:
        failed.append(name)


def docker(*args, ok=True):
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if ok and r.returncode:
        raise SystemExit(f"docker {args[0]} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def cleanup():
    docker("rm", "-f", NAME, ok=False)
    docker("volume", "rm", VOLUME, ok=False)
    shutil.rmtree(WORK, ignore_errors=True)


for s in (signal.SIGHUP, signal.SIGTERM):
    signal.signal(s, lambda *_: sys.exit(1))
if docker("ps", "-aq", "--filter", f"name=^{NAME}$") or docker("volume", "ls", "-q", "--filter", f"name=^{VOLUME}$"):
    raise SystemExit("our container or volume exists already, not starting")
atexit.register(cleanup)
WORK.mkdir()
for key in ("host", "client"):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", key, "-f", str(WORK / key)], check=True)
# The plugin's ssh is the real one. This only keeps our host key out of the login's known_hosts.
(WORK / "bin").mkdir()
(WORK / "bin/ssh").write_text(f'#!/bin/sh\nexec /usr/bin/ssh -o UserKnownHostsFile={WORK}/known_hosts "$@"\n')
(WORK / "bin/ssh").chmod(0o755)
os.environ["PATH"] = f"{WORK}/bin:{os.environ['PATH']}"

SETTINGS = {"env_type": "ssh", "ssh_host": "127.0.0.1", "ssh_user": "agent", "ssh_port": PORT,
            "ssh_key": str(WORK / "client"), "cwd": "/opt/data"}
terminal = types.ModuleType("tools.terminal_tool")
terminal._get_env_config = lambda: SETTINGS
terminal.tool_session_cwd = lambda task: task  # the stand-in: a chat's id is its folder
config = types.ModuleType("terminal_backends.config")
config.coerce_ssh_remote_cwd = lambda folder, backend: folder
for name, module in {"tools": types.ModuleType("tools"), "tools.terminal_tool": terminal,
                     "terminal_backends": types.ModuleType("terminal_backends"),
                     "terminal_backends.config": config}.items():
    sys.modules[name] = module
spec = importlib.util.spec_from_file_location("loop_plugin", ROOT / "plugin/hermes/__init__.py")
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)
warnings = []
handler = logging.Handler()
handler.emit = lambda record: warnings.append(record.getMessage())
plugin.logger.addHandler(handler)
SSH = plugin.ssh_command(SETTINGS)


def agent(command, ok=True, timeout=300):
    """Run a command as the agent over ssh."""
    r = subprocess.run([*SSH, command], capture_output=True, text=True, timeout=timeout)
    if ok and r.returncode:
        raise SystemExit(f"in the sandbox failed: {command}\n{r.stdout[-600:]}{r.stderr[-900:]}")
    return r


def start(image):
    docker("rm", "-f", NAME, ok=False)
    b64 = lambda p: base64.b64encode((WORK / p).read_bytes()).decode()
    docker("run", "-d", "--name", NAME, "--cap-drop", "ALL",
           *(w for c in ("SETUID", "SETGID", "SYS_CHROOT", "FOWNER") for w in ("--cap-add", c)),
           "--security-opt", "no-new-privileges", "--pids-limit", "4096",
           "--memory", "4g", "--memory-swap", "4g",
           *(w for d in ("/alloc", "/local", "/secrets") for w in ("--tmpfs", d)),
           "-e", f"HOST_KEY_B64={b64('host')}", "-e", f"AUTHORIZED_KEYS_B64={b64('client.pub')}",
           "-v", f"{VOLUME}:/opt/data", "-p", f"127.0.0.1:{PORT}:2222", image)
    for _ in range(60):
        if agent("true", ok=False).returncode == 0:
            return
        time.sleep(0.3)
    raise SystemExit("sshd did not answer: " + docker("logs", NAME))


def call(folder, command="ls"):
    """One terminal call through the plugin: how long the gate took, and its refusal."""
    t = time.time()
    said = plugin.before_tool("terminal", {"command": command}, task_id=folder, session_id="s", tool_call_id="c")
    return time.time() - t, (said or {}).get("message")


def peak():
    f = pathlib.Path(f"/sys/fs/cgroup/system.slice/docker-{docker('inspect', '--format', '{{.Id}}', NAME)}.scope/memory.peak")
    return f"{int(f.read_text()) / 1e6:.0f} MB" if f.exists() else "unknown"


def timing(image, places=PLACES):
    print(f"\n== {image}: the shell event, 5 entries, `ls`")
    for label, folder in places.items():
        start(image)  # so the first call is the first loopctl of this container
        cold, why = call(folder)
        runs = [call(folder) for _ in range(10)]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            many = [r for _ in range(3) for r in pool.map(lambda _: call(folder), range(4))]
        warm, busy = [r[0] for r in runs], [r[0] for r in many]
        refused = [w for _, w in [(cold, why), *runs, *many] if w]
        print(f"{label:8} cold {cold:.2f}  warm median {statistics.median(warm):.2f} worst {max(warm):.2f}"
              f"  4 at once median {statistics.median(busy):.2f} worst {max(busy):.2f} s  memory peak {peak()}")
        check(f"{label}: all 23 `ls` allowed", not refused, str(refused[:1])[:300] if refused else "")
        check(f"{label}: fast enough", statistics.median(warm) <= MEDIAN_MAX and max(cold, *warm, *busy) <= WORST_MAX)


def event(name, call_once, n=5):
    took = []
    for _ in range(n):
        t = time.time(); call_once(); took.append(time.time() - t)
    print(f"{name}: median {statistics.median(took):.2f} worst {max(took):.2f} s")


def mcp(folder):
    """Start the server as the plugin's guide does. Return its handshake times and answers."""
    t = time.time()
    p = subprocess.Popen([*SSH, f'cd {folder} && export PATH="$PATH:$HOME/.local/bin" && exec loopctl mcp --host hermes'],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    def ask(i, method, params):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n")
        while True:
            if not select.select([p.stdout], [], [], 30)[0]:
                raise SystemExit(f"mcp gave no answer to {method}")
            line = p.stdout.readline()
            if not line:
                raise SystemExit("mcp ended: " + p.stderr.read()[-600:])
            said = json.loads(line)
            if said.get("id") == i:
                return said
    try:
        hello = ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {"elicitation": {}},
                                      "clientInfo": {"name": "spike", "version": "0"}})
        t1 = time.time() - t
        p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        tools = ask(2, "tools/list", {})
        t2 = time.time() - t
        status = ask(3, "tools/call", {"name": "status", "arguments": {"repository": PLACES["loop"]}})
        return hello, tools, status, t1, t2, time.time() - t
    finally:
        p.kill(); p.wait()


first = f"spike-r1:{VARIANTS[0]}"
start(first)
print("runtime, caps, security:", docker("inspect", "--format", "{{.HostConfig.Runtime}} {{.HostConfig.CapAdd}} {{.HostConfig.CapDrop}} {{.HostConfig.SecurityOpt}}", NAME))
print("kernel, arch:", agent("uname -rm").stdout.strip(), "| loopctl:", agent("loopctl --version").stdout.strip())
agent("cd /opt/data && git clone -q https://github.com/JasperHG90/localstack & cd /opt/data && git clone -q --depth 50 https://github.com/pallets/click & wait")
t = time.time()
agent("cd /opt/data/localstack && loopctl state pull")
print(f"state pulled in {time.time() - t:.1f} s; tickets in it:", agent("ls /opt/data/localstack/.loop/plans | wc -l").stdout.strip())

timing(first)
print("while 6 of the VM's 12 CPUs are busy in this container:", end=" ")
load = subprocess.Popen([*SSH, "for i in 1 2 3 4 5 6; do timeout 12 sh -c 'while :; do :; done' & done; wait"])
time.sleep(1)
runs = [call(PLACES["loop"]) for _ in range(5)]
print(f"median {statistics.median(r[0] for r in runs):.2f} worst {max(r[0] for r in runs):.2f} s")
check("loop, busy: all 5 `ls` allowed", not any(w for _, w in runs))
load.wait()
for variant in VARIANTS[1:]:
    timing(f"spike-r1:{variant}", {"loop": PLACES["loop"]})
if VARIANTS[-1] != VARIANTS[0]:
    start(first)

print("\n== other numbers, loop clone, after one call to warm up")
loop = PLACES["loop"]
call(loop)
event("plain ssh `true`, a fresh connection", lambda: agent("true"), 10)
event("edit event (2 entries)", lambda: plugin.before_tool("write_file", {"path": "README.md"}, task_id=loop))
event("stop event (each turn's end)", lambda: plugin.after_turn(session_id="s", task_id=loop))
terminal.tool_session_cwd = lambda task: task or loop
event("session-start briefing", lambda: plugin._briefing({"session_id": "s"}), 3)

print("\n== refusals")
COMMIT = "git commit --allow-empty -m test"
for folder, command, refuse in [(loop, COMMIT, True), ("/opt/data", f"cd {loop} && {COMMIT}", True),
                                (PLACES["no-loop"], COMMIT, False)]:
    took, why = call(folder, command)
    check(f"in {folder}, `{command}` is {'refused' if refuse else 'allowed'}", bool(why) == refuse, (why or "")[:260])
check("the gates answered, none by failing to run", not any("no answer" in w or "could not" in w for w in warnings), "; ".join(warnings)[:300])

print("\n== loopctl mcp --host hermes over the same ssh options")
for folder in ("/opt/data", loop):
    hello, tools, status, t1, t2, t3 = mcp(folder)
    names = [x["name"] for x in tools.get("result", {}).get("tools", [])]
    info = hello.get("result", {}).get("serverInfo", {})
    check(f"from {folder}: initialize and tools/list answer", "result" in hello and len(names) > 0,
          f"{info.get('name')} {info.get('version')}, {len(names)} tools; {t1:.2f} s, {t2:.2f} s after start")
    bad = "error" in status or status.get("result", {}).get("isError")
    check(f"from {folder}: the tool status works in the loop clone", not bad,
          f"{t3:.2f} s after start" + (json.dumps(status)[:300] if bad else ""))

print("\n== as the agent's user")
who = agent("id -u; sudo -n true 2>&1 | head -1; find /opt/uv /etc/loopctl -not -type l -writable | wc -l; find /opt/uv /etc/loopctl -not -user root | wc -l").stdout.split("\n")
check("nothing of loopctl is writable or owned by another user than root", who[0] == "10000" and who[2:4] == ["0", "0"], " / ".join(who).strip())
TRY = """f=$(readlink -f "$(command -v loopctl)"); d=$(dirname "$(command -v loopctl)")
( echo x >> "$f" ) 2>/dev/null && echo changed
ln -sfn /bin/true "$d/$(basename loopctl)" 2>/dev/null && echo swapped
( echo x >> /etc/loopctl/machine.toml ) 2>/dev/null && echo marked
mv /etc/loopctl /etc/gone 2>/dev/null && echo moved
echo tried"""
said = agent(TRY).stdout.split()
check("writing to loopctl, swapping its link and changing the machine file all fail", said == ["tried"], " ".join(said))
for shown, command in [("plain", "loopctl delegate grant --allow all"),
                       ("no agent marker", "env -u HERMES_AGENT loopctl delegate grant --allow all")]:
    r = agent(f"cd {loop} && {command}", ok=False)
    check(f"delegate grant --allow all refused ({shown})", r.returncode != 0, f"exit {r.returncode}: " + (r.stderr + r.stdout).strip()[:260])
r = agent(f"cd {loop} && loopctl doctor", ok=False)
print("doctor:", next((x for x in (r.stdout + r.stderr).splitlines() if "machine" in x), "no machine line"))

print("\n" + ("FAILED: " + "; ".join(failed) if failed else "all checks hold"))
sys.exit(bool(failed))
