"""Runs the profile `ship` in the real Hermes 1.1.2 gateway: a webhook run whose delegate_task child reviews.

Usage: drive.py ROOT REPO, inside `unshare -rnm` with loopback up. Our plugin, ship_profile.yaml and the
route github-ship come from REPO; the model, GitHub, Telegram, ssh and loopctl are stand-ins. Three setups:
  background  Hermes's default for the delegation, our plugin's turn end as it is in the repository
  inline      delegation.gateway_mode: inline, our plugin's turn end as it is
  design      inline, and our plugin's turn end ignores a child
Exits 0 when the setup `design` does all a review inside the run needs.
"""
import hashlib, hmac, json, os, pathlib, re, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request

ROOT, REPO = map(pathlib.Path, sys.argv[1:3])
sys.path.insert(0, str(ROOT / "drive"))
sys.path.insert(0, str(ROOT / "src"))
import fakes
import hermes_yaml as yaml

OURS = REPO / "deployments/applications/services/hermes"
LOOP = REPO / ".cache/loop-harness/plugin/hermes"
SECRET, CHAT_TOOLS = "not-a-real-secret", ("terminal", "delegate_task", "skill_view", "write_file")
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def load(path):
    return yaml.safe_load(re.sub(r"\$+\{[^}]*\}|\{\{[^}]*\}\}", "1", path.read_text()))


def swap(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


class Model(fakes.Model):
    def next(self, req):
        msgs = req["messages"]
        last = [i for i, m in enumerate(msgs) if m["role"] == "user"][-1]
        if "[ASYNC DELEGATION" in self.text(msgs[last]):
            self.late_knows_run = any("[[run]]" in self.text(m) for m in msgs)
            used = any(m.get("tool_calls") for m in msgs[last:])
            message = {"content": "final answer late"} if used else self.call([("terminal", {"command": "echo late"})], len(msgs))
        else:
            message = super().next(req)
        # Hermes shows the tools of plugins and MCP servers only through tool_call.
        shown = {t["function"]["name"] for t in req.get("tools") or []}
        for c in message.get("tool_calls") or []:
            f = c["function"]
            if f["name"] not in shown and "tool_call" in shown:
                f.update(name="tool_call", arguments=json.dumps({"calls": [{"name": f["name"], "arguments": json.loads(f["arguments"])}]}))
        return {"role": "assistant", "content": None, **message}

    @staticmethod
    def call(step, at):
        return {"tool_calls": [{"id": f"l{at}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}} for n, a in step]}


class GitHub:
    """GitHub and Telegram, as far as the plugin asks them."""
    def __init__(self):
        self.calls = calls = []

        class H(fakes.Base):
            def do_POST(self):
                body = self.body()
                calls.append((self.command, self.path.split("?")[0]))
                answer = {"ok": True, "default_branch": "main"}
                if "/pulls" in self.path:
                    answer = {"number": 1, "html_url": "http://github.invalid/pull/1", "state": "open"} if self.command == "POST" else []
                self.reply(200, json.dumps(answer).encode())
            do_GET = do_POST
        self.port = fakes.serve(H)


def setup(name, inline, end_ignores_child):
    work = pathlib.Path(tempfile.mkdtemp(prefix=f"run-{name}-", dir=ROOT))
    home, shared, sandbox = work / "home", work / "shared", work / "sandbox"
    for d in (home, shared / "home", sandbox / "home/.local/bin", work / "alloc/data"):
        d.mkdir(parents=True)
    (work / "alloc/data/github-token").write_text("not-a-token")
    shutil.copy(ROOT / "drive/loopctl_standin.py", sandbox / "home/.local/bin/loopctl")

    def sh(text):
        return ("terminal", {"command": text})
    spawn = {"tasks": [{"goal": "[[child]] review the change", "context": "First load skill_view(name='loop-harness:loop-reviewer') and follow it."}]}
    scripts = {
        "run": [[sh(f"uname -n; touch {shared}/parent")], [sh("git commit -m parent")], [("mcp__loopctl__review_verdict", {"slug": "by-parent"})],
                [("delegate_task", spawn)]] + ([[sh("echo after")], [("github_ship_done", {"title": "A change", "text": "What changed."})]] if inline else []),
        "child": [[("skill_view", {"name": "loop-harness:loop-reviewer"})], [sh(f"uname -n; touch {shared}/child; sleep 2")], [sh("sleep 2; echo slow")],
                  [sh("git commit -m child")], [("write_file", {"path": f"{shared}/child_write", "content": "x\n"})],
                  [("mcp__loopctl__delegate_grant", {"slug": "by-child"})], [("github_ship_done", {"title": "From the child", "text": "No."})],
                  [("mcp__loopctl__review_verdict", {"slug": "by-child"})]]}
    model, github = Model(scripts), GitHub()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    base = {"model": {"provider": "custom", "default": "fake-model", "base_url": f"http://127.0.0.1:{model.port}/v1", "api_key": "none", "context_length": 128000}}
    ours = load(OURS / "config.yaml")
    route = ours["gateway"]["platforms"]["webhook"]["extra"]["routes"]["github-ship"]
    route |= {"secret": SECRET, "toolsets": [t for t in route["toolsets"] if t != "github"] + ["delegation", "skills", "loopctl"]}
    off = {"allow_lazy_installs": False}
    main = {**base, "security": off, "plugins": {"enabled": ["github_triage"], "disabled": ["hermes-mobile-app-connector"], "auto_apply": False, "auto_update_check_hours": 0},
            "gateway": {"multiplex_profiles": True, "profile_routes": [r for r in ours["gateway"]["profile_routes"] if r["profile"] == "ship"],
                        "platforms": {"webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": port, "rate_limit": 300, "routes": {"github-ship": route}}}}}}
    ship = load(OURS / "ship_profile.yaml")
    ship.pop("fallback_model")
    ship |= base
    ship["agent"]["disabled_toolsets"] = [t for t in ship["agent"]["disabled_toolsets"] if t not in ("delegation", "skills")]
    ship["plugins"]["enabled"] += ["loop-harness", "spike_recorder"]
    ship["terminal"] |= {"cwd": str(shared), "ssh_host": "ship-box", "ssh_port": 2222, "ssh_user": "agent", "ssh_key": str(work / "no-key")}
    ship["mcp_servers"] = {"loopctl": {"command": "ssh", "args": ["-T", "--", "agent@ship-box", "exec $HOME/.local/bin/loopctl mcp --host hermes"],
                                       "protocol": "legacy", "timeout": 60, "enabled": True,
                                       "env": {k: str(v) for k, v in (("SPIKE_WORK", work), ("SPIKE_SHARED", shared), ("SPIKE_SANDBOX", sandbox))}}}
    if inline:
        ship["delegation"] = {"gateway_mode": "inline"}
        ship["timeouts"] = {"tools": {"sequential_call": 3}}  # below the 4 seconds the child takes

    triage = (OURS / "github_triage.py").read_text()
    triage = swap(triage, '"https://api.github.com"', f'"http://127.0.0.1:{github.port}"')
    triage = swap(triage, '"https://api.telegram.org"', f'"http://127.0.0.1:{github.port}"')
    triage = triage.replace("os.environ['TELEGRAM_BOT_TOKEN']", "'none'").replace('os.environ["TELEGRAM_HOME_CHANNEL"]', '"1"')
    code = (OURS / "github_ship.py").read_text()
    code = swap(code, "SANDBOX | {DONE_TOOL}, READS", "SANDBOX | LOOP | ({VERDICT} if in_child() else {DONE_TOOL}), READS")
    code = swap(code, "def in_own_sandbox()", 'VERDICT = "mcp__loopctl__review_verdict"\nLOOP = {"delegate_task", "skill_view"}\n\n\n'
                "def in_child() -> bool:\n    from agent.delegation_context import is_delegated_child_context\n\n"
                "    return is_delegated_child_context()\n\n\ndef in_own_sandbox()")
    if end_ignores_child:
        code = swap(code, "if run and not interrupted:", "if run and not interrupted and not in_child():")
    for folder, config in ((home, main), (home / "profiles/ship", ship)):
        (folder / "plugins/github_triage").mkdir(parents=True)
        (folder / "plugins/github_triage/__init__.py").write_text(triage)
        (folder / "plugins/github_triage/ship.py").write_text(code)
        shutil.copy(OURS / "github_triage.yaml", folder / "plugins/github_triage/plugin.yaml")
        (folder / "config.yaml").write_text(json.dumps(config, indent=1))
        (folder / ".env").write_text("SPIKE_PLACEHOLDER=x\n")
    shutil.copytree(ROOT / "drive/recorder", home / "profiles/ship/plugins/spike_recorder")
    (home / "profiles/ship/plugins/loop-harness").symlink_to(LOOP)

    job = {"id": f"job-{name}", "repository": {"full_name": "someone/something"}, "issue": {"number": 7}, "branch": "hermes/issue-7", "folder": "x", "task": "[[run]]"}
    tables = re.search(r'TABLES = """(.*?)"""', triage, re.S)[1]
    db = home / "github_triage.db"
    with sqlite3.connect(db) as store:
        store.executescript(tables)
        store.execute("INSERT INTO ships (repo, issue, state, job, body, since) VALUES ('someone/something', 7, 'running', ?, ?, ?)", (job["id"], json.dumps(job), time.time()))

    env = {"PATH": f"{ROOT}/drive/shim:{ROOT}/venv/bin:/usr/bin:/bin", "HOME": str(work), "HERMES_HOME": str(home), "LANG": "C.UTF-8", "SPIKE_WORK": str(work),
           "SPIKE_SHARED": str(shared), "SPIKE_SANDBOX": str(sandbox), "NOMAD_ALLOC_DIR": str(work / "alloc"), "GITHUB_SHIP_WEBHOOK_SECRET": SECRET,
           "GITHUB_TRIAGE_WEBHOOK_SECRET": SECRET, "HERMES_YOLO_MODE": "true", "PYTHONDONTWRITEBYTECODE": "1"}
    log = open(work / "gateway.log", "w")
    gateway = subprocess.Popen([str(ROOT / "venv/bin/hermes"), "gateway", "run"], cwd=work, env=env, stdout=log, stderr=log, start_new_session=True)

    def read(path):
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def wait(what, test, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return
            time.sleep(0.2)
        print(f"TIMEOUT: {what}", flush=True)

    def up():
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200
        except OSError:
            return False

    try:
        wait("the gateway", up, 60)
        data = json.dumps(job).encode()
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/webhooks/github-ship", data, {
            "Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + hmac.new(SECRET.encode(), data, hashlib.sha256).hexdigest()}), timeout=20)
        ends = 2 if inline else 3
        wait(f"{ends} ends of a turn", lambda: sum(e["event"] == "end" for e in read(work / "events.jsonl")) >= ends, 60)
        time.sleep(1)
    finally:
        os.killpg(gateway.pid, signal.SIGTERM)
        try:
            gateway.wait(20)
        except subprocess.TimeoutExpired:
            os.killpg(gateway.pid, signal.SIGKILL)

    # What the model was told after each call, by script.
    said = {}
    for _, req in model.requests:
        calls = {}
        for m in req["messages"]:
            for c in m.get("tool_calls") or []:
                f = json.loads(c["function"]["arguments"])
                inner = f["calls"][0] if c["function"]["name"] == "tool_call" else {"name": c["function"]["name"], "arguments": f}
                calls[c["id"]] = (inner["name"], json.dumps(inner["arguments"]))
            if m["role"] == "tool" and m["tool_call_id"] in calls:
                said[calls[m["tool_call_id"]]] = model.text(m)
    return {"events": read(work / "events.jsonl"), "gates": read(sandbox / "home/loopctl.jsonl"), "said": said, "github": github.calls, "late_knows_run": getattr(model, "late_knows_run", None), "work": work,
            "host": sorted(p.name for p in shared.iterdir()), "box": sorted(p.name for p in sandbox.iterdir())}


def answer(out, tool, part=""):
    return next((v for (name, args), v in out["said"].items() if name == tool and part in args), "(never called)")


def tell(out):
    """The order of events, with every id replaced by a short name."""
    names, start = {}, out["events"][0]["t"] if out["events"] else 0
    for e in out["events"]:
        for key in ("session_id", "conversation_id", "task_id", "chat_id", "child_session"):
            if e.get(key):
                e[key] = names.setdefault(e[key], f"id{len(names) + 1}")
        what = e.get("tool") or ""
        if what == "tool_call":
            continue
        ids = " ".join(f"{k}={e[k]}" for k in ("session_id", "conversation_id", "task_id", "child_session", "kw_platform") if e.get(k))
        print(f"  {e['t'] - start:5.1f}s {'child ' if e['is_child'] else 'parent'} {e['event']:5} {what:30} {e['platform']} {e['user_id']} chat={e['chat_id']} row={e['row']} {ids}")


GUARD = "This run may only use"
for name, inline, ignores in (("background", False, False), ("inline", True, False), ("design", True, True)):
    print(f"\n== {name}: gateway_mode {'inline' if inline else 'not set'}, turn end {'ignores a child' if ignores else 'as in the repository'}")
    out = setup(name, inline, ignores)
    tell(out)
    tools = [e for e in out["events"] if e["event"] == "tool"]
    child, parent = [e for e in tools if e["is_child"]], [e for e in tools if not e["is_child"]]
    ends = [e for e in out["events"] if e["event"] == "end"]
    for who, tool, part in (("parent", "terminal", "git commit -m parent"), ("parent", "mcp__loopctl__review_verdict", "by-parent"), ("parent", "delegate_task", ""),
                            ("parent", "terminal", "echo after"), ("parent", "terminal", "echo late"), ("parent", "github_ship_done", "A change"),
                            ("child", "skill_view", ""), ("child", "terminal", "/child;"), ("child", "terminal", "git commit -m child"), ("child", "write_file", ""),
                            ("child", "mcp__loopctl__delegate_grant", ""), ("child", "github_ship_done", "From"), ("child", "mcp__loopctl__review_verdict", "by-child")):
        said = " ".join(answer(out, tool, part).replace(str(out["work"]), "WORK").split())
        if tool == "skill_view" and GUARD not in said:
            said = f"{len(said)} characters, names the skill: {'loop-reviewer' in said}"  # the text is private
        said = re.sub(r"<untrusted_tool_result.*?(stand-in loopctl ran \S+ on \S+).*", r"\1", said)
        said = "REFUSED by our guard" if GUARD in said else said
        print(f"  {who} {tool} {part!r} -> {said[:150]}")
    print("  GitHub got:", out["github"])
    print("  gates ran on:", sorted({g["host"] for g in out["gates"]}), "entries:", sorted({g["entry"] for g in out["gates"] if "entry" in g}), "on the host:", out["host"])

    same = {(e["platform"], e["user_id"], e["chat_id"]) for e in tools}
    check("(a) child and parent reach the guard with one platform, user and chat", child and parent and len(same) == 1)
    check("(d) the child's calls differ: is_delegated_child_context(), session_id and task_id", child and parent
          and not {e["session_id"] for e in child} & {e["session_id"] for e in parent} and not {e["task_id"] for e in child} & {e["task_id"] for e in parent})
    check("(c) on_session_end fires for the child too, in the run's own chat", any(e["is_child"] for e in ends) and len({e["chat_id"] for e in ends}) == 1)
    if name == "background":
        check("control: (b) the result comes back as a new message, after the parent's turn ended", "dispatched" in answer(out, "delegate_task") and "(never" not in answer(out, "terminal", "echo late") and not ends[0]["is_child"])
        check("control: that message starts a new session, which does not know the run's task", out["late_knows_run"] is False and len({e["session_id"] for e in parent}) == 2)
        check("control: the parent's turn end closed the run, so the guard refuses the child", GUARD in answer(out, "mcp__loopctl__review_verdict", "by-child"))
        continue
    check("(b) the child's answer is in the result of delegate_task", "final answer child" in answer(out, "delegate_task"))
    check("the review took longer than timeouts.tools.sequential_call, and was not cut off", json.loads(answer(out, "delegate_task"))["results"][0]["duration_seconds"] > 3)
    after, done = answer(out, "terminal", "echo after"), answer(out, "github_ship_done", "A change")
    if name == "inline":
        check("control: the child's turn end closes the run, so the parent can do nothing after the review", GUARD in after and GUARD in done)
        continue
    check("the parent goes on after the review and opens the pull request", GUARD not in after and "GitHub has it" in done and ("POST", "/repos/someone/something/pulls") in out["github"])
    check("the guard holds in the child: delegate_grant and github_ship_done are refused", GUARD in answer(out, "mcp__loopctl__delegate_grant") and GUARD in answer(out, "github_ship_done", "From"))
    check("review_verdict: refused to the parent, and the child's reached loopctl in the sandbox", GUARD in answer(out, "mcp__loopctl__review_verdict", "by-parent") and "on ship-box" in answer(out, "mcp__loopctl__review_verdict", "by-child")
          and [g["mcp"] for g in out["gates"] if "mcp" in g] == ["review_verdict"])
    check("the child loads the harness's reviewer prompt", "loop-reviewer" in answer(out, "skill_view") and GUARD not in answer(out, "skill_view"))
    check("(e) the harness's gate refuses git commit for parent and child", all("no green stamp" in answer(out, "terminal", f"git commit -m {who}") for who in ("parent", "child")))
    check("(e) every gate ran in ship's sandbox, and so did both shells", {g["host"] for g in out["gates"]} == {"ship-box"} and {"parent", "child", "child_write"} <= set(out["box"]) and out["host"] == ["home"], out["box"])

print(f"\n{sum(checks)} of {len(checks)} checks hold")
sys.exit(0 if checks and all(checks) else 1)
