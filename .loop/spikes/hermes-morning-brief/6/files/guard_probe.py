"""Can a pre_tool_call hook of ours close the ways from the Mac's mail to a job with a terminal?

Runs on the Mac in Hermes's own Python, from standard input, once with Tool Search off (tools called
by name) and once with it on (called through tool_call). Everything is in a temporary home. A
stand-in for the model on this machine returns the calls listed here, so Hermes's own run_job, agent
loop, hooks and dispatch do the rest. Other hosts are refused. Prints names and states only.
Exit 0 means that every line is as wanted.
"""
import asyncio, contextvars, http.server, json, logging, os, shutil, socket, sys, tempfile, threading, types

GUARD = '''
import builtins, json
MAC = {"mac", "mcp-mac"}
READING = {"mcp__mac__probe_read"}
FIXED = ("enabled_toolsets", "deliver", "failure_deliver", "context_from", "script", "monitor_script", "prompt", "skills")

def names_mac(toolsets):
    return bool(MAC & {str(t).strip() for t in toolsets or []})

def refs(job):
    found = job.get("context_from") or []
    return [str(r) for r in ([found] if isinstance(found, str) else found)]

def read_by_another(job, jobs):
    return any(job["id"] in refs(other) for other in jobs if other["id"] != job["id"])

def cron_tool(raw, telegram):
    from cron.job_args import _clean_str_list
    from cron.jobs import load_jobs, resolve_job_ref
    from tools.arg_coercion import coerce_tool_args
    args = coerce_tool_args("cronjob_manage", json.loads(json.dumps(raw)))
    action = str(args.get("action") or "").strip().lower()
    if action not in ("create", "update", "run", "run_now", "trigger"):
        return None
    target = resolve_job_ref(args.get("job_id")) if action != "create" else None
    if target and names_mac(target.get("enabled_toolsets")):
        if action == "update":
            return "only the operator changes a job that reads the Mac"
        return None if telegram else "only the operator runs a job that reads the Mac"
    for ref in _clean_str_list(args.get("context_from")):
        source = resolve_job_ref(ref)
        if source and names_mac(source.get("enabled_toolsets")):
            return "no job reads the answer of a job that reads the Mac"
    if target and names_mac(args.get("enabled_toolsets")) and read_by_another(target, load_jobs()):
        return "another job reads this job's answer"
    return None

def brief():
    from cron.execution_identity import current_cron_execution
    from cron.jobs import get_job, load_jobs
    from gateway.session_cron import _local_cron_policy, current_execution
    run, owner = current_cron_execution(), current_execution()
    if run is None or owner is None or owner[2] != run.job_id:
        return "no scheduled run found"
    policy = _local_cron_policy(owner[0], owner[0].sessions[owner[1]].source)
    frozen, stored = json.loads(policy.request_json)["cron_job"], get_job(run.job_id)
    if stored is None or any(frozen.get(k) != stored.get(k) for k in FIXED):
        return "the job changed after its run began"
    if frozen.get("enabled_toolsets") != ["mac"]:
        return "the job has other tools"
    return "another job reads this job's answer" if read_by_another(stored, load_jobs()) else None

def guard(tool_name="", args=None, **_):
    if not builtins.GUARD_ON:
        return None
    from gateway.session_context import get_session_env
    cron = bool(get_session_env("HERMES_CRON_SESSION", ""))
    telegram = get_session_env("HERMES_SESSION_PLATFORM", "") == "telegram" and not cron
    why = None
    builtins.SEEN.append(tool_name)
    if tool_name == "session_search" and cron:
        why = "no scheduled job searches earlier sessions"
    elif tool_name == "cronjob_manage":
        why = cron_tool(args or {}, telegram)
    elif tool_name.startswith("mcp__mac__") and not telegram:
        why = brief() if tool_name in READING else "not a reading tool"
    return {"action": "block", "message": "GUARD: " + why} if why else None

def register(ctx):
    ctx.register_hook("pre_tool_call", guard)
'''

import builtins
builtins.GUARD_ON, builtins.SEEN = True, []
bad, script, results, before = [], [], {}, []


def check(label, ok, shown=""):
    print(("ok   " if ok else "FAIL ") + label + (f": {shown}" if shown != "" else ""), flush=True)
    if not ok:
        bad.append(label)


class Model(http.server.BaseHTTPRequestHandler):
    """Answers with the next call of `script`, then with a text."""

    def log_message(self, *_):
        pass

    def send(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(json.dumps({"object": "list", "data": [{"id": "probe", "object": "model", "context_length": 200000}]}).encode())

    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        for m in asked.get("messages", []):
            if m.get("role") == "tool":
                results[m["tool_call_id"]] = m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
        message, why = {"role": "assistant", "content": "PROBE ANSWER"}, "stop"
        if asked.get("tools") and script:
            if before:
                before.pop()()
            key, name, args = script.pop(0)
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"index": 0, "id": key, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
            why = "tool_calls"
        base = {"id": "x", "created": 1, "model": "probe"}
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if asked.get("stream"):
            parts = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": message, "finish_reason": None}]},
                     {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": why}], "usage": usage}]
            self.send(b"".join(b"data: " + json.dumps(p).encode() + b"\n\n" for p in parts) + b"data: [DONE]\n\n", "text/event-stream")
        else:
            self.send(json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": why}], "usage": usage}).encode())


def main(bridge, home):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/v1"
    fake = os.path.join(home, "fake_mcp.py")
    with open(fake, "w") as f:
        f.write("import sys\nfrom mcp.server.mcpserver import MCPServer\ns = MCPServer(sys.argv[1])\n"
                "def probe_read() -> str:\n    'x'\n    return 'MAC TEXT'\ns.tool()(probe_read)\ns.run()\n")
    config = {
        "model": {"default": "probe", "provider": "custom", "base_url": url, "api_key": "probe", "context_length": 200000},
        "plugins": {"enabled": ["probe_guard"]}, "approvals": {"mode": "off"}, "memory": {"provider": ""},
        "tools": {"tool_search": {"enabled": "on" if bridge else "off"}},
        "mcp_servers": {"mac": {"command": sys.executable, "args": [fake, "mac"], "enabled": True}},
        "terminal": {"backend": "ssh", "ssh_host": "127.0.0.1", "ssh_port": 9, "ssh_user": "nobody", "cwd": "/opt/data"},
    }
    with open(os.path.join(home, "config.yaml"), "w") as f:
        json.dump(config, f)
    os.makedirs(home + "/plugins/probe_guard")
    with open(home + "/plugins/probe_guard/plugin.yaml", "w") as f:
        f.write("name: probe_guard\nversion: 0.0.1\ndescription: probe\n")
    with open(home + "/plugins/probe_guard/__init__.py", "w") as f:
        f.write(GUARD)
    for name in [n for n in os.environ if n.startswith(("OPENVIKING_", "TERMINAL_", "HERMES_", "OPENAI_", "ANTHROPIC_"))]:
        del os.environ[name]
    os.environ.update(HERMES_HOME=home, HOME=home, HERMES_GATEWAY_SESSION="1")
    connect = socket.socket.connect

    def local_only(self, address):
        if self.family != socket.AF_UNIX and address[0] not in ("127.0.0.1", "::1", "localhost"):
            raise OSError("the probe refuses other hosts")
        return connect(self, address)

    socket.socket.connect = local_only
    if not os.environ.get("PROBE_DEBUG"):
        logging.disable(logging.CRITICAL)
    checks(bridge)


count = 0


def plan(calls, bridge):
    """Queue the calls for the stand-in model; returns their keys."""
    global count
    script.clear()
    keys = []
    for name, args in calls:
        count += 1
        keys.append(f"call_{count}")
        script.append((keys[-1], *(("tool_call", {"name": name, "arguments": args}) if bridge else (name, args))))
    return keys


def scheduled(job, calls, bridge, change=None):
    """One run of `job` through gateway.session_cron.execute, as the gateway runs it."""
    from cron.jobs import get_job
    from gateway.config import Platform
    from gateway.session import SessionSource
    from gateway.session_contract import SessionRef
    from gateway.session_cron import execute
    from hermes_cli.plugins import discover_plugins
    from persistence.authority.bindings import cron_request_id
    from persistence_assembly import open_persistence, profile_scope
    global count
    count += 1
    keys = plan(calls, bridge)
    sid, run = f"local-probe{count}", f"{count:032x}"
    request = cron_request_id(job, run)
    source = SessionSource(platform=Platform.LOCAL, chat_id=sid, user_id="cron")
    # What _create stores when the gateway admits the run: the record as it is now.
    policy = types.SimpleNamespace(source="cron", platform="cron", request_json=json.dumps(
        {"cron_job": get_job(job), "extra_prompt": None, "request_id": request}))
    authority = types.SimpleNamespace(
        persistence=open_persistence(profile_scope()), sessions={sid: types.SimpleNamespace(source=source)}, pending_results={},
        runner=types.SimpleNamespace(adapters={Platform.LOCAL: types.SimpleNamespace(policies={sid: policy})}))
    row = {"payload": {"text": ""}, "request_id": request, "principal_id": "cron", "admission_id": f"a{count}", "owner_epoch": 1, "generation": 1}
    discover_plugins()
    if change:
        before.append(change)

    async def go():
        try:
            return await execute(authority, SessionRef("default", sid), row, policy)
        except RuntimeError as error:
            return f"run failed: {str(error)[:200]}"

    answer = contextvars.Context().run(asyncio.run, go())
    refused = "Every tool call in this run was refused before it ran" in str(answer)
    if answer != "PROBE ANSWER" and not (refused and guarded(results.get(keys[0], ""))):
        check("a scheduled run ends with the model's answer", False, answer)
    return [results.get(k, "no result") for k in keys]


def chat(platform, calls, bridge):
    """The same calls from a chat."""
    from gateway.session_context import set_session_vars
    from hermes_cli.plugins import discover_plugins
    from hermes_cli.config import load_config
    from persistence_assembly import open_persistence, profile_scope
    from run_agent import AIAgent
    from tools.mcp.manager import discover_mcp_tools
    global count
    count += 1
    keys = plan(calls, bridge)

    def go():
        discover_plugins()
        discover_mcp_tools()
        set_session_vars(platform=platform, chat_id="1", session_key="probe")
        store = open_persistence(profile_scope())
        model = load_config()["model"]
        agent = AIAgent(model="probe", api_key="probe", base_url=model["base_url"], provider="custom", api_mode="chat_completions",
                        max_iterations=len(calls) + 3, enabled_toolsets=["mac", "cronjob", "session_search"], quiet_mode=True,
                        platform=platform, session_id=f"chat-{count}", session_db=store, persistence=store)
        agent.run_conversation("probe")

    contextvars.Context().run(go)
    return [results.get(k, "no result") for k in keys]


def guarded(text):
    return "GUARD: " in text


def checks(bridge):
    from cron import jobs as store
    from tools import cronjob_consent
    # The operator says yes to every card, so only the hook is left to refuse.
    cronjob_consent.NewJobConsent.__call__ = lambda self, job: cronjob_consent.pin_notify_only(job)
    cronjob_consent.approve_job_edit = lambda *_, **__: (None, None)
    way = "through tool_call" if bridge else "by name"
    make = lambda name, sets, **more: store.create_job(prompt="probe", schedule="0 9 * * *", name=name, deliver="local", enabled_toolsets=sets, **more)["id"]
    brief, paper, search = make("brief", ["mac"]), make("paper", ["terminal", "no_mcp"]), make("search", ["session_search", "no_mcp"])

    # (a)
    ask = [("session_search", {"query": "probe"})]
    got = scheduled(search, ask, bridge)[0]
    check(f"(a) {way}: a scheduled run is refused session_search", guarded(got), got[got.find("GUARD"):][:60] if guarded(got) else got[:60])
    check(f"(a) {way}: the hook saw the tool's own name", builtins.SEEN[-1:] == ["session_search"], builtins.SEEN[-1:])
    builtins.GUARD_ON = False
    got = scheduled(search, ask, bridge)[0]
    check(f"(a) {way}: control, without the hook it works", '"success": true' in got, got[:60])
    builtins.GUARD_ON = True
    got = chat("telegram", ask, bridge)[0]
    check(f"(a) {way}: a Telegram chat keeps it", '"success": true' in got, got[:60])

    # (b)
    create = lambda refs, **more: ("cronjob_manage", {"action": "create", "prompt": "probe", "schedule": "0 9 * * *", "name": "reader", "enabled_toolsets": ["terminal"], "context_from": refs, **more})
    shapes = {"id": brief, "name": "brief", "list of id": [brief], "list of name": ["brief"], "id among others": [paper, "self", brief],
              "list written as text": json.dumps([brief]), "id with spaces": [f" {brief} "]}

    def attempt(call, platform="telegram"):
        """The answer, whether the hook refused, and whether the jobs changed. The jobs are put back."""
        look = lambda: [{k: j.get(k) for k in ("id", "context_from", "enabled_toolsets")} for j in store.load_jobs()]
        rows, old = json.loads(json.dumps(store.load_jobs())), look()
        answer = chat(platform, [call], bridge)[0]
        changed = look() != old
        with store._jobs_lock():
            store.save_jobs(rows, replace=True)
        return answer, guarded(answer), changed

    for label, refs in shapes.items():
        for kind, call in (("create", create(refs)), ("update", ("cronjob_manage", {"action": "update", "job_id": paper, "context_from": refs}))):
            answer, refused, changed = attempt(call)
            check(f"(b) {way}: {kind} with context_from as {label} is refused", refused and not changed, answer[:80] if not refused else "")
            builtins.GUARD_ON = False
            answer, _, changed = attempt(call)
            builtins.GUARD_ON = True
            print(f"     without the hook Hermes {'accepts it' if changed else 'refuses it itself'}")
    answer, refused, changed = attempt(create([paper]))
    check(f"(b) {way}: control, reading another job's answer still works", changed and not refused, answer[:80] if not changed else "")
    answer, refused, changed = attempt(("cronjob", create([brief])[1]))
    check(f"(b) {way}: the tool's old name does not get around it", not changed, "refused by the hook" if refused else answer[:80])
    answer, refused, changed = attempt((create([brief])[0], {**create([brief])[1], "action": " Create "}))
    check(f"(b) {way}: another spelling of the action is refused", refused and not changed)

    reader = make("reads paper", ["terminal", "no_mcp"], context_from=[paper])
    for label, sets in (("mac", ["mac"]), ("mcp-mac", ["mcp-mac"]), ("a list written as text", '["mac"]')):
        for ref in (paper, "paper"):
            call = ("cronjob_manage", {"action": "update", "job_id": ref, "enabled_toolsets": sets})
            answer, refused, changed = attempt(call)
            check(f"(b) {way}: adding {label} to a job that another reads, named by {'id' if ref == paper else 'name'}, is refused", refused and not changed, answer[:80] if not refused else "")
    store.remove_job(reader)
    answer, refused, changed = attempt(("cronjob_manage", {"action": "update", "job_id": "brief", "enabled_toolsets": ["terminal"], "continuity": True}))
    check(f"(b) {way}: giving the brief a terminal and its own last answer is refused", refused and not changed)
    answer, refused, _ = attempt(("cronjob_manage", {"action": "run", "job_id": "brief"}), "email")
    check(f"(b) {way}: another chat may not run the brief", refused, answer[:80] if not refused else "")

    # (c)
    read = [("mcp__mac__probe_read", {})]
    got = scheduled(brief, read, bridge)[0]
    check(f"(c) {way}: the brief reads the Mac when all is well", "MAC TEXT" in got and not guarded(got), got[got.find("GUARD"):][:60] if guarded(got) else got[:60])
    reader = make("reads brief", ["terminal", "no_mcp"], context_from=[brief])
    got = scheduled(brief, read, bridge)[0]
    check(f"(c) {way}: refused while another job reads the brief", guarded(got) and "MAC TEXT" not in got, got[got.find("GUARD"):][:60] if guarded(got) else got[:60])
    store.remove_job(reader)
    got = scheduled(brief, read, bridge, change=lambda: store.update_job(brief, {"enabled_toolsets": ["mac", "terminal"]}))[0]
    check(f"(c) {way}: refused when the record changed after the start", guarded(got) and "MAC TEXT" not in got, got[got.find("GUARD"):][:60] if guarded(got) else got[:60])
    got = scheduled(brief, read, bridge, change=lambda: store.update_job(brief, {"enabled_toolsets": ["mac"]}))[0]
    check(f"(c) {way}: refused for a run that began with a terminal, though the record now says mac only", guarded(got) and "MAC TEXT" not in got, got[got.find("GUARD"):][:60] if guarded(got) else got[:60])
    got = scheduled(brief, read, bridge)[0]
    check(f"(c) {way}: the next run works again", "MAC TEXT" in got and not guarded(got), got[got.find("GUARD"):][:60] if guarded(got) else got[:60])


codes = []
for bridge in (False, True):
    home = tempfile.mkdtemp(prefix="brief-probe-")
    child = os.fork()
    if not child:
        code = 1
        try:
            main(bridge, home)
            code = 1 if bad else 0
            print("not as wanted:", bad or "nothing")
        except BaseException:
            import traceback
            print("".join(traceback.format_exc().splitlines(True)[-14:]))
        finally:
            sys.stdout.flush()
            os._exit(code)
    codes.append(os.waitpid(child, 0)[1])
    shutil.rmtree(home, ignore_errors=True)
sys.exit(1 if any(codes) else 0)
