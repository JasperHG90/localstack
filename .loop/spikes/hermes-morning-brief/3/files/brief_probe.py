"""What a scheduled job limited to `mac` gets in the installed Hermes, and where its text goes.

Runs on the Mac in Hermes's own Python, from standard input, with SECTION = tools | copies | pdf | previews.
Everything happens in a temporary home. Only settings are read from the live one. The `mac`
server is a stand-in, OpenViking is a recorder on this machine, and any other connection is refused.
Prints names, counts and states only. Exit 0 means that every line of the section is as wanted.
"""
import asyncio, contextvars, http.server, json, logging, os, shutil, socket, subprocess, sys, tempfile, threading, time, types

LIVE, SECTION = "/opt/data", os.environ["SECTION"]
bad = []


def check(label, ok, shown=""):
    print(("ok   " if ok else "FAIL ") + label + (f": {shown}" if shown != "" else ""))
    if not ok:
        bad.append(label)


KEEP = ("memory", "tools", "plugins", "agent", "platform_toolsets", "context", "compression", "sessions", "cron", "tool_budget", "security")
READ = f"""
import json, os
os.environ['HERMES_HOME'] = {LIVE!r}
from hermes_cli.config import load_config
c = load_config()
print('@@' + json.dumps({{k: c[k] for k in {KEEP!r} if k in c}}))
"""
READ_JOBS = f"""
import json, os
os.environ['HERMES_HOME'] = {LIVE!r}
from hermes_cli.config import load_config
from cron.scheduler import _resolve_cron_enabled_toolsets as sets, _resolve_cron_disabled_toolsets as off
from cron.jobs import load_jobs
from tools.toolsets import _select_tool_names as names
c = load_config()
found = [names(sets(j, c), off(c), quiet_mode=True) for j in load_jobs() if j.get('enabled') and not j.get('no_agent')]
print('@@' + json.dumps({{'jobs': len(found), 'terminal': sum('terminal' in n for n in found), 'both': sum({{'terminal', 'session_search'}} <= set(n) for n in found)}}))
"""
found = subprocess.run([sys.executable, "-c", READ], capture_output=True, text=True).stdout
config = json.loads(found.split("@@", 1)[1])

home = tempfile.mkdtemp(prefix="brief-probe-")
seen = []


class Recorder(http.server.BaseHTTPRequestHandler):
    def reply(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        seen.append((self.command, self.path.split("?")[0]))
        body = json.dumps({"status": "ok", "healthy": True, "result": {"status": "ok"}, "version": "0"}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PUT = do_DELETE = reply

    def log_message(self, *_):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fake = os.path.join(home, "fake_mcp.py")
    with open(fake, "w") as f:
        f.write(
            "import sys\nfrom mcp.server.mcpserver import MCPServer\ns = MCPServer(sys.argv[1])\n"
            "def probe_read() -> str:\n    'x'\n    return 'x'\ns.tool()(probe_read)\ns.run()\n")
    config["mcp_servers"] = {n: {"command": sys.executable, "args": [fake, n], "enabled": True} for n in ("mac", "github")}
    config["terminal"] = {"backend": "ssh", "ssh_host": "127.0.0.1", "ssh_port": 9, "ssh_user": "nobody", "cwd": "/opt/data"}
    config["telegram"] = {"extra": {"disable_link_previews": True}}
    config["plugins"]["enabled"] = [*config["plugins"]["enabled"], "probe_hook"]
    with open(os.path.join(home, "config.yaml"), "w") as f:
        json.dump(config, f)
    with open(os.path.join(home, ".env"), "w") as f:
        f.write(f"OPENVIKING_ENDPOINT=http://127.0.0.1:{server.server_port}\nOPENVIKING_API_KEY=probe\n")
    plugins = os.path.join(home, "plugins")
    os.makedirs(plugins + "/probe_hook")
    for name in config["plugins"]["enabled"][:-1]:
        shutil.copytree(f"{LIVE}/plugins/{name}", f"{plugins}/{name}")
    with open(plugins + "/probe_hook/plugin.yaml", "w") as f:
        f.write("name: probe_hook\nversion: 0.0.1\ndescription: probe\n")
    with open(plugins + "/probe_hook/__init__.py", "w") as f:
        f.write(
            "import builtins\nbuiltins.PROBE = []\n"
            "def register(ctx):\n"
            "    def hook(tool_name='', args=None, session_id='', **_):\n"
            "        run = ctx.current_cron_execution()\n"
            "        builtins.PROBE.append((tool_name, session_id, run.job_id if run else None))\n"
            "    ctx.register_hook('pre_tool_call', hook)\n")
    os.environ.update(HERMES_HOME=home, HOME=home)
    for name in [n for n in os.environ if n.startswith(("OPENVIKING_", "TERMINAL_", "HERMES_SESSION"))]:
        del os.environ[name]

    connect = socket.socket.connect

    def local_only(self, address):
        if self.family != socket.AF_UNIX and address[0] not in ("127.0.0.1", "::1", "localhost"):
            raise OSError("the probe refuses other hosts")
        return connect(self, address)

    socket.socket.connect = local_only
    logging.disable(logging.CRITICAL)
    {"tools": tools, "copies": copies, "pdf": pdf, "previews": previews}[SECTION]()


JOB = "aaaaaaaaaaaa"


def in_job(call, session="local-probe"):
    """Run call as run_job does: the cron identity and session values bound, on a copied context."""
    from cron.execution_identity import enter_cron_execution
    from cron.scheduler import _CronRunScope
    from terminal_backends.terminal_scope import install_profile_terminal_scope
    from hermes_cli.plugins import discover_plugins
    discover_plugins()

    def run():
        install_profile_terminal_scope(home)
        job = {"id": JOB, "name": "probe", "deliver": "local"}
        enter_cron_execution(job, "bbbb", {})
        scope = _CronRunScope(job, JOB, "bbbb")
        scope.enter()
        out = []
        worker = threading.Thread(target=contextvars.copy_context().run, args=(lambda: out.append(call(scope.task_id)),))
        worker.start()
        worker.join()
        return out[0] if out else None

    return contextvars.Context().run(run)


class Sandbox:
    """A stand-in for the ssh sandbox that another job left open."""
    env_type, cwd, _remote_home = "ssh", "/opt/data", "/home/agent"

    def __init__(self):
        self.written = 0

    def execute(self, command, stdin_data=None, **_):
        self.written += len(stdin_data or "")
        return {"returncode": 0 if stdin_data else 1, "output": ""}

    def get_temp_dir(self):
        return "/tmp"

    def fetch_realpath(self, path):
        return path

    def fetch_file(self, path, dest, max_bytes=0):
        with open(dest, "wb") as f:
            f.write(b"%PDF-1.4 probe")


def build(asked):
    """The agent of a scheduled job, made by run_job's own function: (agent, offered names, names behind the bridge)."""
    from cron import scheduler as s
    from hermes_cli.config import load_config
    from run_agent import AIAgent
    from agent import tool_executor as te

    def call(task):
        s._init_cron_mcp_tools(JOB)
        setup = s._CronAgentSetup(model="probe", max_iterations=2, runtime={
            "api_key": "x", "base_url": "http://127.0.0.1:9/v1", "provider": "custom", "api_mode": "chat_completions"})
        job = {"id": JOB, **({} if asked is None else {"enabled_toolsets": asked})}
        agent = s._construct_cron_agent(AIAgent, job, load_config(), setup, workdir=None, session_id="local-probe", session_db=None)
        return agent, sorted(t["function"]["name"] for t in agent.tools), sorted(te._tool_search_scoped_names(agent))
    return in_job(call)


BRIDGE = {"tool_search", "tool_describe", "tool_call"}


def tools():
    import sqlite3
    from agent import tool_executor as te
    from agent.agent_runtime_helpers import _pre_tool_block_message
    live = sqlite3.connect(f"file:{LIVE}/state.db?mode=ro", uri=True)
    ids = [i for (i,) in live.execute("select id from sessions where source='cron' order by started_at desc limit 200")]
    print("newest live scheduled sessions: id starts with cron_:", sum(i.startswith("cron_") for i in ids), "| with local-:", sum(i.startswith("local-") for i in ids))

    ours = lambda found: bool(found) and all(n.startswith("mcp__mac__") for n in found)
    agent, names, bridged = build(["mac"])
    direct = set(names) - BRIDGE
    check("job with ['mac'] is offered only the bridge and mac tools", bool(names) and (not direct or ours(direct)), names)
    check("the bridge reaches only mac tools", ours(bridged), bridged)
    check("no other name can be called", not {n for n in agent.valid_tool_names if n not in BRIDGE and not n.startswith("mcp__mac__")})
    _, _, other = build(["github"])
    check("control: the other server is there for a job that names it", "mcp__github__probe_read" in other)

    def through(name):
        return in_job(lambda task: te._unwrap_tool_search_call(agent, "tool_call", {"name": name, "arguments": {}}))

    got = through("mcp__mac__probe_read")
    check("tool_call for a mac tool reaches the hook under the tool's own name", got[0] == "mcp__mac__probe_read" and not got[2], got[0])
    from tools.calls import handle_function_call

    def refused(name):
        """Both ways in: the agent's own unwrapping, then the dispatcher that gets what it leaves."""
        unwrapped = through(name)
        answer = in_job(lambda task: handle_function_call(
            "tool_call", {"name": name, "arguments": {}}, task_id=task, session_id="local-probe",
            enabled_toolsets=agent.enabled_toolsets, disabled_toolsets=agent.disabled_toolsets))
        return unwrapped[0] == "tool_call" and "error" in json.loads(answer)

    for name in ("mcp__github__probe_read", "terminal", "viking_write", "session_search", "cronjob_manage", "memory", "skill_view", "web_search", "connectors__gmail__send"):
        check(f"tool_call refuses {name}", refused(name))
    _, wide, _ = build(["mac", "terminal"])
    check("control: ['mac', 'terminal'] does get a terminal", "terminal" in wide, len(wide))
    _, memory, _ = build(["mac", "memory"])
    check("control: ['mac', 'memory'] does get viking tools", any(n.startswith("viking_") for n in memory), sum(n.startswith("viking_") for n in memory))

    import builtins
    for session in ("local-probe", "local-other"):
        agent.session_id = session
        builtins.PROBE.clear()
        blocked = in_job(lambda task: _pre_tool_block_message(agent, "mcp__mac__probe_read", {}, task, "c1", [])[0])
        got = builtins.PROBE[-1] if builtins.PROBE else None
        check(f"with session id {session} the hook learns the job from ctx.current_cron_execution()", bool(got) and got[2] == JOB, got)
    check("today's guard refuses that job", bool(blocked))


def copies():
    from agent import tool_executor as te
    from cron import scheduler as s
    from cron.scheduler_delivery import _cron_mirror_delivery_enabled as mirrored
    from cron.scheduler_prompt import _inject_context_from
    from cron.jobs import save_job_output
    from hermes_cli.config import load_config
    from tools.results import DEFAULT_BUDGET, DEFAULT_MCP_RESULT_SIZE_CHARS as edge
    import tools.terminal_tool as tt
    cfg = load_config()

    agent, _, _ = build(["mac"])
    manager = agent._memory_manager
    check("the job's agent has the memory provider", bool(manager and manager.providers), [p.name for p in manager.providers] if manager else None)
    turn = [{"role": "user", "content": "read the probe mail please"}, {"role": "assistant", "content": "PROBE ANSWER " * 20}]

    def push(m):
        seen.clear()
        m.on_turn_start(1, turn[0]["content"])
        m.sync_all(turn[0]["content"], turn[1]["content"], session_id="local-probe", messages=turn)
        m.flush_pending(timeout=8)
        m.on_session_end(turn)
        m.on_memory_write("add", "memory", "probe")
        m.flush_pending(timeout=8)
        time.sleep(1)
        return sorted({p for c, p in seen if c != "GET"})

    from agent.memory_manager import MemoryManager
    from plugins.memory.openviking import OpenVikingMemoryProvider
    check("memory: the lab's provider sends nothing of the turn", not (sent := push(manager)), sent)
    plain = MemoryManager()
    plain.add_provider(OpenVikingMemoryProvider())
    plain.initialize_all("local-probe", platform="cron", hermes_home=home)
    check("memory: control, the upstream provider does send it", bool(sent := push(plain)), sent)

    check("mirror into the Telegram session: off unless the job sets attach_to_session",
          (mirrored({}, cfg), mirrored({"attach_to_session": False}, cfg), mirrored({"attach_to_session": True}, cfg)) == (False, False, True))

    from hermes_state import SessionDB
    from pathlib import Path
    from tools.session_search_tool import session_search
    db = SessionDB(Path(home) / "state.db")
    db.create_session("local-brief", "cron")
    db.append_message("local-brief", "user", "write the brief")
    db.append_message("local-brief", "assistant", "zebrafish quarterly probe")
    hit = in_job(lambda task: session_search(query="zebrafish", db=db, current_session_id="local-other"))
    check("session_search in another job does not find the brief's session", "local-brief" not in (hit or ""))
    live = json.loads(subprocess.run([sys.executable, "-c", READ_JOBS], capture_output=True, text=True).stdout.split("@@", 1)[1])
    print("live: enabled agent jobs", live["jobs"], "| with a terminal", live["terminal"], "| with a terminal and session_search", live["both"])

    text = "PROBE ANSWER"
    save_job_output(JOB, s._run_doc_header({"id": JOB}, "probe", JOB, "p", prompt_stamp="**Prompt Characters:** 1\n")
                    + f"**Response Characters:** {len(text)}\n## Response\n\n{text}\n")
    prompt, _ = _inject_context_from({"id": "cccccccccccc", "context_from": [JOB]}, "do it")
    check("Hermes itself keeps the answer from a job that names this one in context_from", text not in prompt)

    def spill(size):
        ref = te._ToolCallRef("mcp__mac__probe_read", {}, "", "call1", [])
        in_job(lambda task: te._spill_tool_result(te._ToolCallRef(ref.name, {}, task, "call1", []), "x" * size, DEFAULT_BUDGET))

    box = Sandbox()
    spill(edge + 1)
    tt._active_environments["default"] = box
    spill(edge)
    check(f"a mac result of {edge} characters is not copied to the sandbox", box.written == 0, box.written)
    spill(edge + 1)
    check("a longer one is not copied to a sandbox that another job left open", box.written == 0, box.written)

    def turn_of(count):
        box.written = 0
        rows = [{"role": "tool", "tool_call_id": f"c{i}", "content": "x" * (edge - 1)} for i in range(count)]
        from tools.results import enforce_turn_budget, result_environment
        in_job(lambda task: enforce_turn_budget(rows, env=result_environment(task), config=DEFAULT_BUDGET))
        return box.written

    check("four such results in one turn are not copied", turn_of(4) == 0)
    print("characters copied when one turn holds five of them:", turn_of(5))


def pdf():
    import tools.terminal_tool as tt
    from gateway.platforms.base import BasePlatformAdapter as Base
    from terminal_backends.terminal_scope import install_profile_terminal_scope
    path = "/opt/data/newspaper/probe-does-not-exist.pdf"

    def deliver(which):
        """What the gateway's queue does: no session is bound."""
        def run():
            install_profile_terminal_scope(home)
            files, text = Base.extract_media(f"brief\nMEDIA:{which}")
            return len(files), len(Base.filter_media_delivery_paths(files))
        return contextvars.Context().run(run)

    check("the line is read as one attachment", deliver(path)[0] == 1)
    cold = deliver(path)[1]
    tt._active_environments["default"] = Sandbox()
    warm = deliver(path)[1]
    check("control: with a sandbox connection open the PDF arrives", warm == 1, warm)
    tt._active_environments.clear()
    copied = os.path.join(home, "cache", "documents")
    os.makedirs(copied, exist_ok=True)
    with open(copied + "/probe.pdf", "wb") as f:
        f.write(b"%PDF-1.4 probe")
    check("a copy on the Mac arrives without a sandbox connection", deliver(copied + "/probe.pdf")[1] == 1)
    print("idle sandbox connections close after seconds:", tt._get_env_config()["lifetime_seconds"])
    check("a job without a terminal gets the PDF from the sandbox", cold == 1, cold)


def previews():
    from gateway.config import Platform, load_gateway_config
    from plugins.platforms.telegram import standalone
    from plugins.platforms.telegram.adapter import TelegramAdapter
    from gateway.delivery import DeliveryRouter, DeliveryTarget
    calls = []

    class Bot:
        def __getattr__(self, name):
            async def call(*args, **kw):
                calls.append((name, kw))
                return types.SimpleNamespace(message_id=1)
            return call

        async def do_api_request(self, name, api_kwargs=None, **_):
            calls.append((name, api_kwargs))
            return {"message_id": 1}

    os.environ["TELEGRAM_BOT_TOKEN"] = "1:probe"
    loaded = load_gateway_config().platforms.get(Platform.TELEGRAM)
    check("telegram.extra.disable_link_previews reaches the adapter's settings", bool(loaded and loaded.extra.get("disable_link_previews")))
    file = os.path.join(home, "probe.pdf")
    with open(file, "wb") as f:
        f.write(b"%PDF-1.4 probe")
    standalone._telegram_bot = lambda *a, **k: Bot()
    link = "see https://example.invalid/x"
    table = link + "\n\n| a | b |\n|---|---|\n| 1 | 2 |"

    def off(kw):
        options = kw.get("link_preview_options")
        return bool(kw.get("disable_web_page_preview") or (options["is_disabled"] if isinstance(options, dict) else getattr(options, "is_disabled", False)))

    unset = TelegramAdapter(types.SimpleNamespace(**{**vars(loaded), "extra": {}}))
    unset._bot = Bot()
    asyncio.run(unset.send("1", link))
    check("control: without the setting a link may show a preview", not any(off(kw) for name, kw in calls if name == "send_message"))
    for rich in (False, True):
        loaded.extra["rich_messages"] = rich
        adapter = TelegramAdapter(loaded)
        adapter._bot = Bot()
        config_ = types.SimpleNamespace(filter_silence_narration=True, get_home_channel=lambda *_: None)
        router = DeliveryRouter(config_, {Platform.TELEGRAM: adapter})
        transport = types.SimpleNamespace(adapter=adapter, is_relay=False, send=lambda p, c, t, metadata=None: adapter.send(c, t, metadata=metadata))
        target = DeliveryTarget(platform=Platform.TELEGRAM, chat_id="1", is_explicit=True)
        lanes = {
            "live text": lambda t: router._deliver_to_platform(target, t, {"job_id": JOB}, transport=transport),
            "live document": lambda t: adapter.send_document("1", file),
            "standalone text": lambda t: standalone.standalone_send(loaded, "1", t),
            "standalone text and file": lambda t: standalone.standalone_send(loaded, "1", t, media_files=[(file, False)]),
        }
        for lane, send in lanes.items():
            for kind, text in (("link", link), ("table", table), ("long", (link + " word\n") * 400)):
                calls.clear()
                asyncio.run(send(text))
                texts = [kw for name, kw in calls if name in ("send_message", "sendRichMessage")]
                media = [kw for name, kw in calls if name.startswith("send_") and name != "send_message" and name != "send_chat_action"]
                check(f"rich={rich} {lane}, {kind}", bool(calls) and all(map(off, texts)),
                      f"{len(texts)} text sends with previews off, {len(media)} file sends, {sum(bool(m.get('caption')) for m in media)} with a caption")


code = 1
try:
    main()
    code = 1 if bad else 0
    print("not as wanted:", bad or "nothing")
except BaseException:
    import traceback
    print("".join(traceback.format_exc().splitlines(True)[-12:]))
finally:
    shutil.rmtree(home, ignore_errors=True)
    sys.stdout.flush()
    os._exit(code)
