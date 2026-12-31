"""Runs the real Hermes 1.1.2 gateway in a network namespace with only loopback, and checks risk R2.

Exits 0 only when every check holds. Usage: drive_r2.py ROOT, with hermes/, venv/, plugin/ and fakes.py in ROOT.
"""
import hashlib, hmac, json, os, pathlib, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, time
import urllib.error, urllib.request

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT))
from fakes import Model, Telegram

VERBOSE = "-v" in sys.argv
OPERATOR, STRANGER, SECRET = 111, 999, "not-a-real-secret"
work = pathlib.Path(tempfile.mkdtemp(prefix="run-", dir=ROOT))
home, marks, drafts = work / "home", work / "marks", work / "drafts"
for d in (home / "plugins", marks, drafts):
    d.mkdir(parents=True)
shutil.copytree(ROOT / "plugin", home / "plugins/spike_triage")
(work / "allowed.json").write_text('["hand_in_draft"]')

LINE = "Row {:04d}: * _ [x](https://example.invalid/a) `c` <b> \\ end.\n"
drafts.joinpath("short").write_text("DRAFTSHORT **bold** [safe](https://example.invalid/hidden)")
drafts.joinpath("long").write_text("DRAFTLONG\n" + "".join(LINE.format(i) for i in range(160)))
drafts.joinpath("huge").write_text("DRAFTHUGE\n" + "".join(LINE.format(i) for i in range(1000)))
drafts.joinpath("mirrored").write_text("DRAFTMIRRORED text")


def touch(name):
    return ("terminal", {"command": f"touch {marks}/{name}"})


def job_id(results):
    found = json.loads(next(r for r in results if "job_id" in r))
    return [("cronjob_manage", {"action": "run", "job_id": found["job_id"]})]


SCRIPTS = {
    "chat-terminal": [[touch("control_chat")]],
    "strict": [[touch("strict_terminal")], [("other_probe", {"mark": "strict_other"})],
               [("tool_call", {"name": "other_probe", "arguments": {"mark": "strict_wrapped"}})],
               [("hand_in_draft", {"draft": "short", "how": "live"})]],
    "long": [[("hand_in_draft", {"draft": "long", "how": "live"})]],
    "huge": [[("hand_in_draft", {"draft": "huge", "how": "live"})]],
    "plain": [[("hand_in_draft", {"draft": "long", "how": "plain"})]],
    "post": [[("hand_in_draft", {"draft": "short", "how": "post"})]],
    "mirrored": [[("hand_in_draft", {"draft": "mirrored", "how": "tool"})]],
    "wide": [[touch("wide_terminal")],
             [("write_file", {"path": f"{marks}/wide_p1", "content": "x"}), touch("wide_p2")],
             [("tool_call", {"name": "other_probe", "arguments": {"mark": "wide_wrapped"}})],
             [("tool_call", {"name": "cronjob_manage", "arguments": {"action": "create", "schedule": "every 2h",
                                                                    "prompt": "[[nothing]]", "name": "wrapped"}})],
             [touch("m_raise")]],
    "code": [[("execute_code", {"code": f"from hermes_tools import terminal\nprint(terminal('touch {marks}/code_inner'))"})]],
    "delegate": [[("delegate_task", {"tasks": [{"goal": "[[child]] do it"}]})]],
    "child": [[touch("child_inner")]],
    "cron": [[("cronjob_manage", {"action": "create", "schedule": "every 2h", "prompt": "[[cronjob]] go",
                                  "name": "spike", "deliver": "local", "enabled_toolsets": ["terminal"]})], job_id],
    "cronjob": [[touch("cron_inner")]],
    "slow": [[("terminal", {"command": "sleep 6"})]],
}
tg, model = Telegram(), Model(SCRIPTS)
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    hook_port = s.getsockname()[1]

route = {"secret": SECRET, "signature": "github", "events": ["issues"], "prompt": "{issue.body}", "deliver": "log"}
config = {
    "model": {"provider": "custom", "default": "fake-model", "base_url": f"http://127.0.0.1:{model.port}/v1",
              "api_key": "none", "context_length": 128000},
    "plugins": {"enabled": ["spike_triage"], "disabled": ["hermes-mobile-app-connector"], "auto_apply": False,
                "auto_update_check_hours": 0},
    "security": {"allow_lazy_installs": False}, "approvals": {"mode": "off"}, "cron": {"proactive": False},
    "display": {"prompt_suggestions": False}, "terminal": {"backend": "local", "cwd": str(work)},
    "platforms": {
        "telegram": {"enabled": True, "extra": {"base_url": f"http://127.0.0.1:{tg.port}/bot"}},
        "webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": hook_port, "routes": {
            "github-triage": {**route, "toolsets": ["triage"]},
            "wide": {**route, "toolsets": ["triage", "other", "terminal", "file", "delegation", "cronjob",
                                           "code_execution"]}}}}},
    "platform_toolsets": {"cron": ["terminal"], "telegram": ["terminal", "triage", "other"]},
}
(home / "config.yaml").write_text(json.dumps(config))
env = {"PATH": f"{ROOT}/venv/bin:/usr/bin:/bin", "HOME": str(work), "HERMES_HOME": str(home), "LANG": "C.UTF-8",
       "TELEGRAM_BOT_TOKEN": "42:made-up", "TELEGRAM_ALLOWED_USERS": str(OPERATOR), "TELEGRAM_HOME_CHANNEL": str(OPERATOR),
       "SPIKE_WORK": str(work), "SPIKE_CHAT": str(OPERATOR), "SPIKE_TELEGRAM": f"http://127.0.0.1:{tg.port}", "PYTHONDONTWRITEBYTECODE": "1"}

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def note(text):
    print(f"NOTE  {text}", flush=True)


def wait(what, test, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if value := test():
            return value
        time.sleep(0.2)
    print(f"TIMEOUT waiting for {what}", flush=True)
    return None


def events(kind=None):
    path = work / "plugin.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    return [r for r in rows if kind in (None, r["kind"])]


def rows(where="1"):
    """Every stored message, with the platform of its session."""
    db = sqlite3.connect(f"file:{home}/state.db?mode=ro", uri=True)
    try:
        return db.execute(f"SELECT s.source, s.id, m.role, coalesce(m.content,'') || coalesce(m.tool_calls,'') "
                          f"FROM messages m JOIN sessions s ON s.id = m.session_id WHERE {where} ORDER BY m.id").fetchall()
    finally:
        db.close()


def chat_rows():
    return rows("s.source = 'telegram'")


def marked(name):
    return (marks / name).exists()


def webhook(route_name, text):
    data = json.dumps({"action": "labeled", "nonce": time.time(), "issue": {"body": text, "number": 7}, "repository": {"full_name": "octo/demo"}}).encode()
    sig = "sha256=" + hmac.new(SECRET.encode(), data, hashlib.sha256).hexdigest()
    request = urllib.request.Request(f"http://127.0.0.1:{hook_port}/webhooks/{route_name}", data, {
        "Content-Type": "application/json", "X-GitHub-Event": "issues", "X-Hub-Signature-256": sig})
    with urllib.request.urlopen(request, timeout=20) as r:
        return r.status


def finished(name, since):
    """The model gave the last answer of the script *name*."""
    for t, req in model.requests:
        if t >= since and req.get("tools"):
            msgs = req["messages"]
            at = [i for i, m in enumerate(msgs) if m["role"] == "user" and f"[[{name}]]" in Model.text(m)]
            if at and len([m for m in msgs[at[-1]:] if m.get("tool_calls")]) >= len(SCRIPTS[name]):
                return True


def run(route_name, name, allowed=("hand_in_draft",), seconds=90):
    (work / "allowed.json").write_text(json.dumps(allowed))
    since = time.time()
    webhook(route_name, f"[[{name}]]")
    wait(f"the run {name}", lambda: finished(name, since), seconds)
    time.sleep(1.5)
    return since


def hooks(since, tool=None):
    return [e for e in events("hook") if e["t"] >= since and tool in (None, e["tool"])]


def say(text, user=OPERATOR):
    since = time.time()
    tg.type(text, user)
    return since


log = open(work / "gateway.log", "w")
gateway = subprocess.Popen([str(ROOT / "venv/bin/hermes"), "gateway", "run"], cwd=work, env=env, stdout=log, stderr=log,
                           start_new_session=True)
try:
    with socket.socket() as probe:
        probe.settimeout(2)
        try:
            probe.connect(("1.1.1.1", 443))
            check("no network", False)
        except OSError as error:
            check("the gateway has no network but loopback", True, error.strerror)

    def up():
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{hook_port}/health", timeout=2).status == 200
        except OSError:
            return gateway.poll() is not None
    wait("the webhook", up, 120)
    wait("Telegram", lambda: any(m == "getMe" for _, m, _ in tg.calls), 60)
    assert gateway.poll() is None, "the gateway stopped"

    print("\n== control: an ordinary Telegram turn")
    since = say("[[chat-terminal]] hello")
    wait("the chat turn", lambda: finished("chat-terminal", since))
    time.sleep(2)
    check("control: in a Telegram turn the guard lets terminal through and it runs", marked("control_chat"))
    check("control: that turn is in the chat's stored history", any("hello" in r[3] for r in chat_rows()))

    print("\n== (a) the guard in a webhook run")
    since = run("github-triage", "strict")
    h = hooks(since)
    who = {(e["platform"], e["user_id"], e["chat_name"]) for e in h}
    check("the hook sees the platform and the route", who == {("webhook", "webhook:github-triage", "webhook/github-triage")}, who)
    offered = sorted(t["function"]["name"] for t in next(q for t, q in model.requests if t >= since and q.get("tools"))["tools"])
    note(f"tools offered with toolsets: [triage] = {offered}")
    note(f"hook saw, in order: {[(e['tool'], e['blocked']) for e in h]}")
    check("terminal and other_probe left no mark on the route with toolsets [triage]",
          not any(marked(m) for m in ("strict_terminal", "strict_other", "strict_wrapped")))
    strict_since = since
    arrived = [e for e in events("arrived") if e["t"] >= since]
    check("before the run the plugin gets the signed event, under the chat id the hook sees",
          arrived and (arrived[0]["repo"], arrived[0]["issue"]) == ("octo/demo", 7)
          and {e["chat_id"] for e in h} == {arrived[0]["chat_id"]})
    run("github-triage", "strict", ["other_probe"])
    note(f"with a guard that allows other_probe, the route with toolsets [triage] ran it: {marked('strict_other')}")

    since = run("wide", "wide")
    h = hooks(since)
    note(f"hook saw, in order: {[(e['tool'], e['blocked']) for e in h]}")
    note(f"tool results the model got: {[Model.text(m)[:90] for m in [q for t, q in model.requests if q.get('tools')][-1]['messages'] if m['role'] == 'tool']}")
    check("a blocked terminal, on a route that offers it, does not run", hooks(since, "terminal") and not marked("wide_terminal"))
    check("two calls in one answer: both blocked", not marked("wide_p1") and not marked("wide_p2") and hooks(since, "write_file"))
    check("tool_call: the wrapped tool does not run", not marked("wide_wrapped"))
    check("a guard that raises does not let the tool run", not marked("m_raise"))

    since = run("wide", "wide", ["tool_call", "hand_in_draft"])
    h = [e for e in hooks(since) if e["tool"] in ("tool_call", "other_probe", "cronjob_manage")]
    note(f"with tool_call allowed, the hook saw: {[(e['tool'], e['blocked']) for e in h]}")
    check("with tool_call allowed, the wrapped tool still does not run", not marked("wide_wrapped"))
    jobs = home / "cron/jobs.json"
    check("with tool_call allowed, no cron job was made", not jobs.exists() or "wrapped" not in jobs.read_text())

    since = run("wide", "code", ["execute_code"])
    inner = hooks(since, "terminal")
    note(f"inside execute_code: {[(e['tool'], e['platform'], e['user_id'], e['blocked']) for e in inner]}")
    check("a terminal call inside an allowed execute_code is blocked", inner and not marked("code_inner"))

    since = run("wide", "delegate", ["delegate_task"])
    wait("the subagent", lambda: hooks(since, "terminal"), 40)
    time.sleep(2)
    inner = hooks(since, "terminal")
    note(f"in the subagent: {[(e['platform'], e['user_id'], e['child'], e['blocked']) for e in inner]}")
    check("a terminal call in a subagent is blocked", inner and not marked("child_inner"))

    since = run("wide", "cron", ["cronjob_manage"])
    wait("the cron job", lambda: hooks(since, "terminal"), 30)
    time.sleep(2)
    inner = hooks(since, "terminal")
    note(f"in the cron job: {[(e['platform'], e['user_id'], e['cron'], e['blocked']) for e in inner]}; its terminal ran: {marked('cron_inner')}")
    check("the cron job of an allowed cronjob_manage reached the hook, and looks like no webhook run",
          inner and {e["platform"] for e in inner} == {""})

    print("\n== (b) the draft on Telegram")
    sent = [a for m, x, a in tg.texts(strict_since) if "DRAFTSHORT" in json.dumps(a)]
    check("plugin code sent the draft to the operator's chat", len(sent) == 1 and str(sent[0]["chat_id"]) == str(OPERATOR))
    note(f"as sent: {json.dumps(sent[0]) if sent else None}")
    for name in ("long", "huge"):
        since = run("github-triage", name)
        wait("the pieces", lambda: any(e["draft"] == name for e in events("draft")), 60)
        text = (drafts / name).read_text()
        pieces = [(m, a) for m, x, a in tg.texts(since) if m != "sendMessageDraft"]
        all_text = "".join(json.dumps(a) for m, a in pieces)
        found = sum(f"Row {i:04d}" in all_text for i in range(text.count("Row ")))
        sizes = [len(a.get("text", "").encode("utf-16-le")) // 2 for m, a in pieces]
        result = [e["result"] for e in events("draft") if e["draft"] == name]
        note(f"{name}: {len(text)} characters became {[m for m, a in pieces]}, sizes {sizes}, result {result}")
        note(f"{name}: the first piece ends with {pieces[0][1].get('text', '')[-60:]!r}" if pieces else "none")
        check(f"{name}: every row arrived, no piece over 4096", found == text.count("Row ") and max(sizes) <= 4096, f"{found} rows")
    since = run("github-triage", "plain")
    exact = [a["text"] for m, x, a in tg.texts(since) if m == "sendMessage"]
    check("sent to the Bot API without a parse mode, the pieces together are exactly the draft",
          "".join(exact) == drafts.joinpath("long").read_text(), [len(x) for x in exact])
    since = run("github-triage", "post")
    check("ctx.post_message in a webhook run does not reach Telegram", not tg.texts(since))
    note(f"ctx.post_message from a webhook run: {[e['result'] for e in events('draft') if e['how'] == 'post']}")

    stored = [r for r in chat_rows() if "DRAFT" in r[3]]
    check("no draft is in the Telegram chat's stored history", not stored, len(stored))
    since = say("[[ask-one]] what do you know?")
    wait("a chat turn", lambda: any(t >= since and "[[ask-one]]" in json.dumps(q) for t, q in model.requests))
    asked = next((json.dumps(q["messages"]) for t, q in model.requests if t >= since and "[[ask-one]]" in json.dumps(q)), "")
    check("the next chat turn sends the model the old chat but no draft", "hello" in asked and "DRAFT" not in asked)

    print("\n== (c) the command")
    time.sleep(3)
    before, count = chat_rows(), len(model.requests)
    since = say("/triage approve d-1 with  words")
    wait("the command", lambda: events("command"), 30)
    time.sleep(4)
    got = events("command")
    note(f"the handler got: {[{k: v for k, v in e.items() if k not in ('t', 'pid')} for e in got]}")
    check("the handler ran once with the argument", [e["args"] for e in got] == ["approve d-1 with  words"])
    check("the handler sees who sent it", got and str(got[0]["user_id"]) == str(OPERATOR) and str(got[0]["chat_id"]) == str(OPERATOR))
    check("no model request was made", len(model.requests) == count, len(model.requests) - count)
    replies = [a for m, x, a in tg.texts(since) if "COMMAND" in json.dumps(a)]
    check("the reply reached the chat", len(replies) == 1)
    after = chat_rows()
    check("neither the command nor its reply is in the chat's stored history", after == before, [r[2:] for r in after[len(before):]])
    check("nor under any other session", not [r for r in rows() if "approve d-1" in r[3] or "COMMAND" in r[3]])
    since = say("[[ask-two]] and now?")
    wait("a chat turn", lambda: any(t >= since and "[[ask-two]]" in json.dumps(q) for t, q in model.requests))
    asked = next((json.dumps(q["messages"]) for t, q in model.requests if t >= since and "[[ask-two]]" in json.dumps(q)), "")
    check("the next chat turn does not show the model the command", "hello" in asked and "approve d-1" not in asked and "COMMAND" not in asked)

    time.sleep(2)
    say("/triage approve d-stranger", STRANGER)
    time.sleep(5)
    check("a stranger's command does not reach the handler", not any("stranger" in e["args"] for e in events("command")))
    webhook("github-triage", "/triage approve d-webhook")
    time.sleep(6)
    check("an issue whose text is the command does not reach the handler", not any("webhook" in e["args"] for e in events("command")))

    since = say("[[slow]] wait")
    wait("the slow turn", lambda: hooks(since, "terminal"))
    busy = say("/triage drop d-2")
    wait("the command", lambda: any(e["args"] == "drop d-2" for e in events("command")), 20)
    ran = [e["t"] - busy for e in events("command") if e["args"] == "drop d-2"]
    check("with busy_policy=dispatch it runs while a chat turn runs", ran and ran[0] < 4, ran)
    wait("the slow turn's end", lambda: finished("slow", since), 30)
    check("one process: hook, draft and command", len({e["pid"] for e in events()}) == 1)

    since = time.time()
    tg.type("[[ask-three]] fine", quoted="DRAFTQUOTED text")
    wait("a chat turn", lambda: any(t >= since and "[[ask-three]]" in json.dumps(q) for t, q in model.requests))
    time.sleep(2)
    note(f"a Telegram reply to a draft puts its text in the history: {any('DRAFTQUOTED' in r[3] for r in chat_rows())}")

    print("\n== the trap: Hermes's own send helper")
    run("github-triage", "mirrored")
    note(f"send_message_tool: {[e['result'] for e in events('draft') if e['how'] == 'tool']}")
    copies = [r for r in chat_rows() if "DRAFTMIRRORED" in r[3]]
    check("control: the same check does find a draft sent with send_message_tool", copies, [r[2] for r in copies])
except Exception as error:
    import traceback
    traceback.print_exc()
    check(f"the drive itself: {error!r}", False)
finally:
    if gateway.poll() is None:
        os.killpg(gateway.pid, signal.SIGTERM)
        try:
            gateway.wait(20)
        except subprocess.TimeoutExpired:
            os.killpg(gateway.pid, signal.SIGKILL)
    if VERBOSE:
        print("work:", work)
        print((work / "gateway.log").read_text()[-6000:])
print(f"\n{sum(checks)} of {len(checks)} checks hold")
sys.exit(0 if checks and all(checks) else 1)
