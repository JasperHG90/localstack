"""Spike: what a pre_tool_call hook sees of each kind of turn in a Telegram chat.

Starts Hermes's own `gateway.run` in a temporary HERMES_HOME. Its real Telegram adapter talks to a
stand-in Bot API on loopback, and its model is a stand-in on loopback. Typed turns enter as Telegram
updates; automatic ones are started by Hermes's own machinery. All text is invented.

Usage: guard_turns.py HERMES_SRC VENV_PYTHON
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, zlib, struct
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

SRC, PY = sys.argv[1], sys.argv[2]
ROOT = Path(tempfile.mkdtemp(prefix="guard-turns.", dir="/var/tmp"))
HOME, USER = ROOT / "state", ROOT / "user"
HOME.mkdir(mode=0o700); USER.mkdir()
OUT, KEY = ROOT / "probe.jsonl", ROOT / "key.json"
ME = 1001
T0 = time.time()

def log(*a):
    print(f"[{time.time()-T0:6.1f}]", *a, flush=True)

PLUGIN = '''
import json, threading, time
from pathlib import Path
OUT, KEY, INJECT = Path({out!r}), Path({key!r}), Path({inject!r})
def see(tool_name="", args=None, session_id="", **_):
    if tool_name != "probe_tool":
        return None
    from gateway import session_context as sc
    from agent.delegation_context import is_delegated_child_context
    event = sc._SESSION_TURN_EVENT.get()
    row = dict(label=(args or {{}}).get("label", ""), event=event is not None,
               internal=getattr(event, "internal", "missing"), pin=getattr(event, "inherit_channel_pin", "missing"),
               origin=sc.bound_turn_origin(), msgid=sc.get_session_env("HERMES_SESSION_MESSAGE_ID", ""),
               platform=sc.get_session_env("HERMES_SESSION_PLATFORM", ""), cron=sc.get_session_env("HERMES_CRON_SESSION", ""),
               child=is_delegated_child_context(), session=session_id)
    with OUT.open("a") as f:
        f.write(json.dumps(row) + "\\n")
    if not row["child"]:
        KEY.write_text(json.dumps(dict(session_key=sc.get_session_env("HERMES_SESSION_KEY", ""), session_id=session_id)))
    return None
def tool(args, **_):
    time.sleep(float(args.get("wait") or 0))
    return json.dumps({{"ok": True}})
def register(ctx):
    ctx.register_hook("pre_tool_call", see)
    ctx.register_tool("probe_tool", "probe", dict(name="probe_tool", description="probe", parameters=dict(
        type="object", properties=dict(label=dict(type="string"), wait=dict(type="number")), required=["label"])), tool)
    def injector():
        while True:
            time.sleep(.3)
            if INJECT.exists():
                ask = json.loads(INJECT.read_text()); INJECT.unlink()
                print("INJECT", ctx.inject_message(ask.pop("text"), **ask), flush=True)
    threading.Thread(target=injector, daemon=True).start()
'''

# ---------------------------------------------------------------- stand-in model
LOCK = threading.Lock()
MODEL_LOG = ROOT / "model.log"

def text_of(content):
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content or "")

def decide(body):
    """(tool name, args) or final text, from the last user message and what this turn did already."""
    messages = body.get("messages", [])
    at = max((i for i, m in enumerate(messages) if m["role"] == "user"), default=-1)
    said = text_of(messages[at]["content"]) if at >= 0 else ""
    tools = {t["function"]["name"] for t in body.get("tools") or []}
    if "judge" in body.get("model", ""):
        return json.dumps({"verdict": "continue", "reason": "more to do"}), said
    if not tools & {"probe_tool", "tool_call"}:
        return "K_IMAGE a plain grey square", said
    after = messages[at + 1:]
    done = [m for m in after if m["role"] == "assistant" and m.get("tool_calls")]
    label = " ".join(said.split())[:60] + " | " + ",".join(dict.fromkeys(re.findall(r"K_[A-Z0-9_]+", said)))
    steps = [("probe_tool", {"label": label})]
    for act in re.findall(r"ACT:([a-z]+)(?:=(K_[A-Z_]+))?", said):
        if act[0] == "hold":
            steps.append(("probe_tool", {"label": "(hold) " + label, "wait": 7}))
        if act[0] == "longhold":
            steps.append(("probe_tool", {"label": "(hold) " + label, "wait": 40}))
        if act[0] == "bg":
            steps.append(("terminal", {"command": "sleep 2; echo " + act[1], "background": True, "notify_on_complete": True}))
        if act[0] == "delegate":
            steps.append(("delegate_task", {"goal": act[1] + " count to three", "context": "invented"}))
    if len(done) < len(steps):
        name, args = steps[len(done)]
        # Hermes hides plugin tools behind `tool_call`, as it does the Mac's tools.
        return ((name, args) if name in tools else ("tool_call", {"name": name, "arguments": args})), said
    if "ACT:slowfinal" in said:
        time.sleep(6)
    return "done", said

class Model(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.reply(b'{"object":"list","data":[]}')
    def reply(self, data, kind="application/json"):
        try:
            self.send_response(200); self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        move, said = decide(body)
        with LOCK, MODEL_LOG.open("a") as f:
            f.write(json.dumps([body.get("model"), " ".join(said.split())[:300], move]) + "\n")
        if isinstance(move, str):
            message, why = {"role": "assistant", "content": move}, "stop"
        else:
            call = {"index": 0, "id": "c%d" % time.time_ns(), "type": "function",
                    "function": {"name": move[0], "arguments": json.dumps(move[1])}}
            message, why = {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
        usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        if body.get("stream"):
            chunks = [{"id": "x", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": message, "finish_reason": None}]},
                      {"id": "x", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": why}], "usage": usage}]
            self.reply("".join("data: %s\n\n" % json.dumps(c) for c in chunks).encode() + b"data: [DONE]\n\n", "text/event-stream")
        else:
            self.reply(json.dumps({"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": why}], "usage": usage}).encode())

# ---------------------------------------------------------------- stand-in Telegram Bot API
UPDATES, NEXT, SENT = [], [1], []
def png():
    raw = b"".join(b"\0" + b"\x80" * 24 for _ in range(8))
    def chunk(k, d): return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
CHAT = {"id": ME, "type": "private", "first_name": "Op"}

class Telegram(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def answer(self, result, ok=True):
        data = json.dumps({"ok": ok, "result": result} if ok else {"ok": False, "error_code": 400, "description": result}).encode()
        try:
            self.send_response(200 if ok else 400); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass
    def do_GET(self):
        data = b"OggS" + b"\0" * 400 if self.path.endswith(".oga") else png()
        self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        kind = self.headers.get("Content-Type", "")
        if "json" in kind: form = json.loads(raw or b"{}")
        elif "multipart" in kind:
            form = {}
            for p in BytesParser().parsebytes(b"Content-Type: " + kind.encode() + b"\r\n\r\n" + raw).walk():
                if name := p.get_param("name", header="content-disposition"): form[name] = (p.get_payload(decode=True) or b"").decode("utf-8", "replace")
        else: form = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
        method = self.path.rsplit("/", 1)[-1].lower()
        if method == "getupdates":
            offset, until = int(form.get("offset") or 0), time.time() + min(float(form.get("timeout") or 0), 3)
            while True:
                with LOCK:
                    if offset > 0: UPDATES[:] = [u for u in UPDATES if u["update_id"] >= offset]
                    ready = list(UPDATES)
                if ready or time.time() > until: return self.answer(ready)
                time.sleep(.05)
        if method == "getme":
            return self.answer({"id": 42, "is_bot": True, "first_name": "Bot", "username": "invented_bot", "can_join_groups": True,
                                "can_read_all_group_messages": False, "supports_inline_queries": False})
        if method == "getwebhookinfo": return self.answer({"url": "", "has_custom_certificate": False, "pending_update_count": 0})
        if method == "getchat": return self.answer({**CHAT, "accent_color_id": 0, "max_reaction_count": 1, "accepted_gift_types": {k: False for k in ("unlimited_gifts", "limited_gifts", "unique_gifts", "premium_subscription", "gifts_from_channels")}})
        if method == "getfile": return self.answer({"file_id": form["file_id"], "file_unique_id": "u" + form["file_id"], "file_size": 404, "file_path": "voice/v.oga" if form["file_id"] == "voice" else "photos/p.png"})
        if method == "createforumtopic": return self.answer("Bad Request: the chat is not a forum", ok=False)
        if method.startswith("send") and method != "sendchataction" or method.startswith("editmessage"):
            with LOCK:
                SENT.append(str(form.get("text", ""))[:200]); NEXT[0] += 1; mid = NEXT[0]
            return self.answer({"message_id": int(form.get("message_id") or mid), "date": int(time.time()), "chat": CHAT, "text": form.get("text", "x")})
        return self.answer(True)

def say(text=None, **extra):
    with LOCK:
        NEXT[0] += 1; n = NEXT[0]
        message = {"message_id": n, "date": int(time.time()), "chat": CHAT,
                   "from": {"id": ME, "is_bot": False, "first_name": "Op"}, **extra}
        if text is not None:
            message["text"] = text
            if text.startswith("/"): message["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        UPDATES.append({"update_id": n, "message": message})
    log("operator sends:", text or extra.get("caption") or "(voice)")

# ---------------------------------------------------------------- driver
def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler); server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_port

def rows():
    return [json.loads(l) for l in OUT.read_text().splitlines()] if OUT.exists() else []

def wait(pattern, count=1, timeout=45):
    end = time.time() + timeout
    while time.time() < end:
        if len([r for r in rows() if re.search(pattern, r["label"])]) >= count: return True
        time.sleep(.1)
    log("TIMEOUT waiting for", pattern, count); return False

def quiet(seconds=3.0):
    """No model call for this long: the chat is idle."""
    end = time.time() + 40
    while time.time() < end:
        last = MODEL_LOG.stat().st_mtime if MODEL_LOG.exists() else 0
        if time.time() - last > seconds: return
        time.sleep(.2)

model_port, tg_port = serve(Model), serve(Telegram)
BASE = f"http://127.0.0.1:{model_port}/v1"
aux = {"provider": "custom", "model": "aux", "base_url": BASE, "api_key": "x"}
(HOME / "config.yaml").write_text(json.dumps({
    "_config_version": 61, "gateway": {"multiplex_profiles": False},
    "model": {"provider": "custom", "default": "stand-in", "base_url": BASE, "context_length": 128000},
    "auxiliary": {"title_generation": {"enabled": False}, "vision": aux, "compression": aux, "goal_judge": {**aux, "model": "judge"}},
    "platforms": {"telegram": {"enabled": True, "extra": {"base_url": f"http://127.0.0.1:{tg_port}/bot", "base_file_url": f"http://127.0.0.1:{tg_port}/file/bot"}}},
    "platform_toolsets": {"telegram": ["terminal", "delegation", "skills", "probe"], "cli": ["probe"]},
    "plugins": {"enabled": ["guardprobe"], "disabled": ["hermes-mobile-app-connector"], "auto_apply": False, "auto_update_check_hours": 0,
                "entries": {"guardprobe": {"allow_gateway_injection": True}}},
    "security": {"allow_lazy_installs": False}, "cron": {"proactive": False}, "display": {"prompt_suggestions": False},
    "approvals": {"mode": "off"}, "goals": {"max_turns": 20}, "loops": {"min_interval_seconds": 5},
    "terminal": {"backend": "local", "cwd": str(USER)},
    "stt": {"provider": "fake", "providers": {"fake": {"type": "command", "command": f"{PY} -I {ROOT}/stt.py {{input_path}} {{output_path}}"}}},
}))
(ROOT / "stt.py").write_text("import sys,pathlib\npathlib.Path(sys.argv[2]).write_text('K_VOICE what is on today')\n")
(HOME / "models_dev_cache.json").write_text(json.dumps({"hermes-test-offline": {"id": "hermes-test-offline", "env": [], "models": {}}}))
plugin = HOME / "plugins" / "guardprobe"; plugin.mkdir(parents=True)
(plugin / "plugin.yaml").write_text(json.dumps({"name": "guardprobe", "version": "1.0"}))
(plugin / "__init__.py").write_text(PLUGIN.format(out=str(OUT), key=str(KEY), inject=str(ROOT / "inject.json")))
skill = HOME / "skills" / "demo-skill"; skill.mkdir(parents=True)
(skill / "SKILL.md").write_text("---\nname: demo-skill\ndescription: An invented skill.\n---\n# Demo\nDo what the user asks.\n")
# Nothing but loopback is reachable: every other host goes to a closed proxy port.
ENV = {"PATH": f"{Path(PY).parent}:/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(USER), "HERMES_HOME": str(HOME), "PYTHONPATH": SRC,
       "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "OPENAI_API_KEY": "loopback-only", "OPENAI_BASE_URL": BASE,
       "HERMES_TELEGRAM_DISABLE_FALLBACK_IPS": "1", "TELEGRAM_BOT_TOKEN": "42:INVENTEDINVENTEDINVENTEDINVENTED000", "TELEGRAM_ALLOWED_USERS": str(ME), "TELEGRAM_HOME_CHANNEL": str(ME),
       "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1,localhost",
       "https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "no_proxy": "127.0.0.1,localhost"}
BOOT = [0]
def boot():
    BOOT[0] += 1
    out = (ROOT / f"gateway{BOOT[0]}.log").open("w")
    proc = subprocess.Popen([PY, "-m", "gateway.run"], cwd=SRC, env=ENV, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    log("gateway boot", BOOT[0]); return proc
def child(code):
    done = subprocess.run([PY, "-c", code], cwd=SRC, env=ENV, capture_output=True, text=True, timeout=90)
    log("helper:", (done.stdout.strip() or done.stderr.strip()[-600:])); return done.stdout.strip()
def stop(proc, how):
    os.killpg(proc.pid, how) if how == signal.SIGKILL else proc.send_signal(how)
    try: proc.wait(60)
    except subprocess.TimeoutExpired: os.killpg(proc.pid, signal.SIGKILL); proc.wait()
    log("gateway stopped with", how.name)

KINDS = []  # (kind, name, label pattern, how many wanted)
def kind(who, name, pattern): KINDS.append((who, name, pattern))

def scenarios(proc):
    kind("typed", "plain text", r"^K_PLAIN ")
    say("K_PLAIN hello"); wait("^K_PLAIN ", timeout=90); quiet()
    kind("typed", "photo with caption", r"\| (?:K_IMAGE,)?K_PHOTO|\| K_PHOTO")
    say(caption="K_PHOTO look", photo=[{"file_id": "photo", "file_unique_id": "uphoto", "width": 8, "height": 8, "file_size": 404}]); wait("K_PHOTO"); quiet()
    kind("typed", "voice note", r"^(?!\(hold).*K_VOICE")
    say(voice={"file_id": "voice", "file_unique_id": "uvoice", "duration": 2, "mime_type": "audio/ogg", "file_size": 404}); wait("K_VOICE"); quiet()
    kind("typed", "skill command", r"K_SKILL")
    say("/demo_skill K_SKILL go"); wait("K_SKILL"); quiet()
    kind("typed", "/queue while busy", r"^K_QUEUE_BUSY")
    say("K_HOLD_A ACT:hold"); wait(r"\(hold\) K_HOLD_A"); say("/queue K_QUEUE_BUSY next"); wait("^K_QUEUE_BUSY"); quiet()
    kind("typed", "/queue while idle", r"^K_QUEUE_IDLE")
    say("/queue K_QUEUE_IDLE next"); wait("^K_QUEUE_IDLE", timeout=15); quiet()
    kind("typed", "/steer joins a typed turn", r"^\[OUT-OF-BAND.*K_STEER_TYPED")
    say("K_HOLD_B ACT:hold"); wait(r"\(hold\) K_HOLD_B"); say("/steer K_STEER_TYPED also this"); wait(r"OUT-OF-BAND.*K_STEER_TYPED"); quiet()
    kind("typed", "/steer left over after a typed turn", r"^(?!.OUT-OF-BAND).*K_STEER_LATE")
    say("K_SLOW ACT:slowfinal"); wait("^K_SLOW"); time.sleep(1.5); say("/steer K_STEER_LATE too late"); wait("K_STEER_LATE", timeout=25); quiet()
    kind("typed", "/steer while idle", r"K_STEER_IDLE")
    say("/steer K_STEER_IDLE hm"); wait("K_STEER_IDLE", timeout=15); quiet()
    kind("typed", "/retry", r"^K_AGAIN")
    say("K_AGAIN once"); wait("^K_AGAIN"); quiet(); say("/retry"); wait("^K_AGAIN", 2); quiet()
    kind("typed", "message while busy", r"K_BUSY_MSG")
    say("K_HOLD_C ACT:hold"); wait(r"\(hold\) K_HOLD_C"); say("K_BUSY_MSG do this instead"); wait("K_BUSY_MSG"); quiet()

    kind("auto", "background process notice", r"^(?!K_BG).*K_PROC_ONE")
    say("K_BG_ONE ACT:bg=K_PROC_ONE"); wait(r"^(?!K_BG).*K_PROC_ONE"); quiet()
    kind("auto", "process notice behind a busy typed turn", r"^(?!K_BG|\(hold).*K_PROC_TWO")
    say("K_BG_TWO ACT:bg=K_PROC_TWO ACT:hold"); wait(r"^(?!K_BG|\(hold).*K_PROC_TWO"); quiet()
    kind("typed", "delegated child of a typed turn", r"TASK: K_CHILD_TYPED")
    kind("auto", "delegated result", r"^\[ASYNC DELEGATION.*K_CHILD_TYPED")
    say("K_DELEG ACT:delegate=K_CHILD_TYPED"); wait("TASK: K_CHILD_TYPED"); wait(r"^\[ASYNC DELEGATION.*K_CHILD_TYPED"); quiet()

    kind("auto", "/loop tick", r"^./loop wakeup.*K_LOOP_ONE")
    kind("auto", "delegated child of a /loop tick", r"TASK: K_CHILD_AUTO")
    say("/loop 5s K_LOOP_ONE ACT:delegate=K_CHILD_AUTO --times 1 --later"); wait("K_LOOP_ONE"); wait("TASK: K_CHILD_AUTO"); quiet(); say("/loop stop"); time.sleep(1)
    kind("auto", "/loop tick behind a busy typed turn", r"^(?!\(hold).*K_LOOP_BEHIND")
    say("/loop 5s K_LOOP_BEHIND --times 1 --later"); time.sleep(1.5); say("K_HOLD_D ACT:hold"); wait("K_LOOP_BEHIND"); quiet(); say("/loop stop"); time.sleep(1)
    kind("auto", "/steer joins a /loop tick", r"^\[OUT-OF-BAND.*K_STEER_INTO")
    kind("typed", "/queue behind a /loop tick", r"^K_QUEUE_LOOP")
    say("/loop 5s K_LOOP_TWO ACT:hold --times 1 --later"); wait(r"^\(hold\).*K_LOOP_TWO"); say("/queue K_QUEUE_LOOP mine"); say("/steer K_STEER_INTO_LOOP mine")
    wait(r"OUT-OF-BAND.*K_STEER_INTO"); wait("^K_QUEUE_LOOP"); quiet(); say("/loop stop"); time.sleep(1)
    kind("typed", "message while a /loop tick is busy", r"K_BUSY_LOOP")
    say("/loop 5s K_LOOP_THREE ACT:hold --times 1 --later"); wait(r"^\(hold\).*K_LOOP_THREE"); say("K_BUSY_LOOP mine"); wait("K_BUSY_LOOP", timeout=25); quiet(); say("/loop stop"); time.sleep(1)
    kind("typed", "/steer left over after a /loop tick", r"^(?!.OUT-OF-BAND).*K_STEER_TAIL")
    say("/loop 5s K_LOOP_FOUR ACT:slowfinal --times 1 --later"); wait("K_LOOP_FOUR"); time.sleep(1.5); say("/steer K_STEER_TAIL mine"); wait("K_STEER_TAIL", timeout=25); quiet(); say("/loop stop"); time.sleep(1)

    kind("auto", "plugin inject_message(session_key)", r"K_INJECT_KEY")
    (ROOT / "inject.json").write_text(json.dumps({"text": "K_INJECT_KEY from a plugin", "session_key": json.loads(KEY.read_text())["session_key"]})); wait("K_INJECT_KEY"); quiet()
    kind("auto", "plugin inject_message(origin)", r"K_INJECT_ORIGIN")
    (ROOT / "inject.json").write_text(json.dumps({"text": "K_INJECT_ORIGIN from a plugin", "origin": {"platform": "telegram", "chat_id": str(ME), "chat_type": "dm", "user_id": str(ME)}})); wait("K_INJECT_ORIGIN"); quiet()

    kind("typed", "/goal, its first round", r"^K_GOAL")
    kind("auto", "/goal, later rounds", r"^\[Continuing.*K_GOAL")
    say("/goal K_GOAL write an invented poem"); wait("K_GOAL", 4, timeout=60); say("/goal pause"); time.sleep(1); quiet()
    before = len([r for r in rows() if "K_GOAL" in r["label"]])
    say("/goal resume"); wait("K_GOAL", before + 1, timeout=20); say("/goal clear"); time.sleep(1); quiet()
    after = [i for i, r in enumerate(rows()) if "K_GOAL" in r["label"]]
    if len(after) > before: marks.append((after[before], "/goal resume, its first round")); kind("mixed", "/goal resume, typed, starts a goal round", "^/goal resume, its")

    sid = json.loads(KEY.read_text())["session_id"]
    kind("auto", "session heartbeat", r"^\[Heartbeat.*K_HEART")
    def restart(how, helper=None):
        n = len(rows()); stop(proc[0], how)
        if helper: child(helper)
        proc[0] = boot(); return n
    kind("auto", "turn Hermes resumes by itself after a restart", "^RESUMED")
    def alone(start, how):
        """Turns that start after a boot while nobody types."""
        time.sleep(25); quiet(); found = range(start, len(rows())); marks.extend((i, "RESUMED") for i in found)
        log(f"after {how}: {len(found)} turn(s) started without a message")
    kind("typed", "message after a restart cut off a typed turn", r"K_AFTER_TYPED")
    say("K_HOLD_E ACT:longhold"); wait(r"\(hold\).*K_HOLD_E"); time.sleep(1)
    alone(restart(signal.SIGTERM), "SIGTERM in a typed turn"); say("K_AFTER_TYPED hello"); wait("K_AFTER_TYPED"); quiet()
    kind("typed", "message after a restart cut off a /loop tick", r"K_AFTER_LOOP")
    say("/loop 5s K_LOOP_FIVE ACT:longhold --times 1 --later"); wait(r"^\(hold\).*K_LOOP_FIVE"); time.sleep(1)
    alone(restart(signal.SIGTERM), "SIGTERM in a /loop tick"); say("/loop stop"); time.sleep(1); say("K_AFTER_LOOP hello"); wait("K_AFTER_LOOP"); quiet()
    kind("typed", "/queue that waited through a restart", r"K_QUEUE_RESTART")
    say("K_HOLD_G ACT:longhold"); wait(r"\(hold\).*K_HOLD_G"); say("/queue K_QUEUE_RESTART mine"); time.sleep(1.5)
    beat = f"from hermes_cli.heartbeat import *; from hermes_cli import heartbeat as h\nm=HeartbeatManager(session_id={sid!r}); s=m.set('K_HEART look around', 60); s.created_at-=40; h.save_heartbeat({sid!r}, s); print('heartbeat saved', h.load_heartbeat({sid!r}) is not None)"
    restart(signal.SIGTERM, beat); wait("K_QUEUE_RESTART", timeout=60)
    wait(r"^\[Heartbeat.*K_HEART", timeout=90); say("/loop stop"); time.sleep(2); quiet()
    say("K_HOLD_F ACT:longhold"); wait(r"\(hold\).*K_HOLD_F", timeout=60); time.sleep(1)
    alone(restart(signal.SIGKILL), "SIGKILL in a typed turn")
    log("Hermes logged 'settled interrupted (not replayed)'", (HOME / "logs" / "gateway.log").read_text().count("settled interrupted (not replayed)"), "time(s)")
    say("K_PLAIN after the restarts"); wait("^K_PLAIN after", timeout=40); quiet()

    kind("auto", "session handed over from the command line", r"handed off")
    done = subprocess.run([PY, "-m", "hermes_cli.main", "chat", "-q", "K_CLI hello"], cwd=SRC, env=ENV, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    log("command line chat exit", done.returncode, (done.stderr or done.stdout)[-300:].replace("\n", " ") if done.returncode else "")
    cli = [r["session"] for r in rows() if r["label"].startswith("K_CLI")]
    if cli:
        child(f"from hermes_cli.cli_commands_handoff import _local_handoff_store as s\nd=s(); print('handoff requested', d.coordination.request_handoff(session_id={cli[-1]!r}, platform='telegram')); d.close()")
        wait("handed off", timeout=60); quiet()
        say("K_PLAIN after the handoff"); wait("^K_PLAIN after the handoff", timeout=40); quiet()

def show(r):
    return f"event={'yes' if r['event'] else 'NO'} internal={r['internal']} inherit_channel_pin={r['pin']} turn_origin={r['origin']} message_id={'set' if r['msgid'] else 'empty'}"

marks, proc, crashed = [], [None], None
try:
    proc[0] = boot(); scenarios(proc)
except BaseException as error:  # noqa: BLE001
    crashed = error; log("driver stopped:", repr(error))
finally:
    if proc[0] and proc[0].poll() is None: stop(proc[0], signal.SIGKILL)

seen = rows()
for start, name in marks:
    if start < len(seen): seen[start]["label"] = name + ": " + seen[start]["label"]
print("\n=== every call of the probe tool, in order (child: made by a delegated child)")
for r in seen: print(f"  {r['label'][:110]!r} child={r['child']} platform={r['platform']} cron={r['cron']!r} {show(r)}")
print("\n=== by kind")
wrong = mid_wrong = missing = 0
for who, name, pattern in KINDS:
    hits = [r for r in seen if re.search(pattern, r["label"])]
    if not hits:
        missing += 1; print(f"  NOT RUN  {who:5} {name}"); continue
    for view in dict.fromkeys(show(r) for r in hits):
        r = next(r for r in hits if show(r) == view)
        operator = r["event"] and r["internal"] is False and r["pin"] is False
        if who == "mixed":
            print(f"  counted in neither: {name}: {view} (x{sum(show(h) == view for h in hits)})"); continue
        ok = operator == (who == "typed"); wrong += not ok
        by_id = bool(r["msgid"]) and r["origin"] is None
        mid_wrong += by_id != (who == "typed")
        print(f"  {'ok   ' if ok else 'WRONG'}    {who:5} {name}: {view} (x{sum(show(h) == view for h in hits)}){'' if by_id == (who == 'typed') else '  [message id rule: WRONG]'}")
print(f"\nplan's rule wrong: {wrong}; fallback rule (message id set, no turn_origin) wrong: {mid_wrong}; kinds not run: {missing}")
if os.environ.get("KEEP"): print("kept", ROOT)
else: shutil.rmtree(ROOT, ignore_errors=True)
sys.exit(1 if wrong or crashed or not seen else 0)
