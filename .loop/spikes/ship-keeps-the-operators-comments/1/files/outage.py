"""A webhook run of the profile `ship` in the real Hermes 1.1.2 gateway, with an outage of the model in the middle.

Usage, from the repository's root: outage.py HERMES_ROOT (holds src/ and venv/). Model and webhook are on loopback.
The model answers the first call, then 503 for OUTAGE seconds, then works again. Two setups:
  today        a fallback model that refuses the chat with a 400, as Gemini did
  no-fallback  ship_profile.yaml without fallback_model
Exits 0 when the run dies in `today` and finishes in `no-fallback`. Our guard plugin is left out.
"""
import hashlib, hmac, json, os, pathlib, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT, REPO, OUTAGE, SECRET = pathlib.Path(sys.argv[1]), pathlib.Path.cwd(), 15, "not-a-real-secret"
sys.path.insert(0, str(ROOT / "src"))
import hermes_yaml as yaml

RECORDER = '''
import json, os, time
def put(**row):
    with open(os.environ["SPIKE_EVENTS"], "a") as f:
        f.write(json.dumps({"t": time.time(), **row}, default=str) + "\\n")
def register(ctx):
    from gateway.session_context import get_session_env
    ctx.register_hook("pre_tool_call", lambda tool_name="", args=None, **kw: put(event="tool", tool=tool_name, args=args, platform=get_session_env("HERMES_SESSION_PLATFORM", ""), user=get_session_env("HERMES_SESSION_USER_ID", "")))
    ctx.register_hook("on_session_end", lambda **kw: put(event="end", **{k: kw.get(k) for k in ("completed", "interrupted", "platform", "failure_attempts")}))
'''


class Model:
    def __init__(self, refuses=False):
        self.answers, self.down_from = [], None
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *_): pass
            def reply(self, code, data, kind="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            def do_GET(self):
                self.reply(200, b'{"object":"list","data":[{"id":"fake-model","object":"model"}]}')
            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                now, done = time.time(), sum(bool(m.get("tool_calls")) for m in req["messages"])
                code = 200
                if refuses:
                    code = 400
                elif done == 1:
                    outer.down_from = outer.down_from or now
                    code = 503 if now - outer.down_from < OUTAGE else 200
                outer.answers.append((now, code, bool(req.get("stream")), done))
                if code != 200:
                    text = "Function call is missing a thought_signature" if code == 400 else "service unavailable"
                    return self.reply(code, json.dumps({"error": {"message": text, "code": code}}).encode())
                msg, end = {"role": "assistant", "content": "final answer"}, "stop"
                if done < 2 and req.get("tools"):
                    msg = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": f"c{done}", "type": "function",
                           "function": {"name": "terminal", "arguments": json.dumps({"command": f"echo step{done + 1}"})}}]}
                    end = "tool_calls"
                base = {"id": "x", "created": 1, "model": "fake-model"}
                use = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
                if not req.get("stream"):
                    return self.reply(200, json.dumps({**base, "object": "chat.completion", "usage": use, "choices": [{"index": 0, "message": msg, "finish_reason": end}]}).encode())
                parts = [{"choices": [{"index": 0, "delta": msg, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": end}]}, {"choices": [], "usage": use}]
                self.reply(200, ("".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", **p}) + "\n\n" for p in parts) + "data: [DONE]\n\n").encode(), "text/event-stream")

        server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_address[1]}/v1"


def run(name, fallback):
    work = pathlib.Path(tempfile.mkdtemp(prefix=f"run-{name}-", dir=pathlib.Path(__file__).parent))
    home, model, other = work / "home", Model(), Model(refuses=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    text = (REPO / "deployments/applications/services/hermes/ship_profile.yaml").read_text()
    ship = yaml.safe_load(re.sub(r"\$+\{[^}]*\}|\{\{[^}]*\}\}", "1", text))
    for key in ("fallback_model", "mcp_servers", "terminal"):
        ship.pop(key, None)
    ship["model"] = {"provider": "custom", "default": "fake-model", "base_url": model.url, "api_key": "none", "context_length": 128000}
    if fallback:
        ship["fallback_model"] = {"provider": "custom", "model": "other-model", "base_url": other.url, "api_key": "none"}
    ship["plugins"]["enabled"] = ["spike_recorder"]
    print(f"\n== {name}: agent section has auto_recovery_cycles={ship['agent'].get('auto_recovery_cycles')} api_max_retries={ship['agent'].get('api_max_retries')} (None: Hermes's default)")
    user = "webhook:github-ship"
    main = {"model": ship["model"], "security": ship["security"], "plugins": {"auto_apply": False, "auto_update_check_hours": 0},
            "gateway": {"multiplex_profiles": True, "profile_routes": [{"name": "github-ship", "platform": "webhook", "user_id": user, "profile": "ship"}],
                        "platforms": {"webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": port, "routes": {
                            "github-ship": {"secret": SECRET, "signature": "github", "toolsets": ["terminal"], "deliver": "log", "prompt": "{task}"}}}}}}}
    plugin = home / "profiles/ship/plugins/spike_recorder"
    plugin.mkdir(parents=True)
    (plugin / "__init__.py").write_text(RECORDER)
    (plugin / "plugin.yaml").write_text("name: spike_recorder\nversion: 0.0.1\ndescription: Records tool calls and turn ends.\n")
    for folder, config in ((home, main), (home / "profiles/ship", ship)):
        (folder / "config.yaml").write_text(json.dumps(config))
        (folder / ".env").write_text("SPIKE_PLACEHOLDER=x\n")
    events = work / "events.jsonl"
    env = {"PATH": f"{ROOT}/venv/bin:/usr/bin:/bin", "HOME": str(work), "HERMES_HOME": str(home), "LANG": "C.UTF-8",
           "SPIKE_EVENTS": str(events), "PYTHONDONTWRITEBYTECODE": "1"}
    log = open(work / "gateway.log", "w")
    gateway = subprocess.Popen([str(ROOT / "venv/bin/hermes"), "gateway", "run"], cwd=work, env=env, stdout=log, stderr=log, start_new_session=True)
    read = lambda: [json.loads(x) for x in events.read_text().splitlines()] if events.exists() else []

    def up():
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200
        except OSError:
            return False

    def wait(test, seconds):
        end = time.time() + seconds
        while time.time() < end and not test():
            time.sleep(0.2)

    try:
        wait(up, 60)
        data = json.dumps({"task": "invented task"}).encode()
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/webhooks/github-ship", data, {"Content-Type": "application/json",
            "X-GitHub-Delivery": "d1", "X-Hub-Signature-256": "sha256=" + hmac.new(SECRET.encode(), data, hashlib.sha256).hexdigest()}), timeout=20)
        wait(lambda: any(e["event"] == "end" for e in read()), 90)
        time.sleep(1)
    finally:
        os.killpg(gateway.pid, signal.SIGTERM)
        try:
            gateway.wait(20)
        except subprocess.TimeoutExpired:
            os.killpg(gateway.pid, signal.SIGKILL)

    zero = model.down_from or time.time()
    rows = [(t, f"model answers {c}{'' if s else ' (not a stream)'}") for t, c, s, _ in model.answers]
    rows += [(t, f"FALLBACK answers {c}") for t, c, _, _ in other.answers]
    rows += [(e["t"], f"{e['event']}: " + json.dumps({k: v for k, v in e.items() if k not in ("t", "event")})) for e in read()]
    for t, what in sorted(rows):
        print(f"  {t - zero:6.1f}s  {what}")
    seen = set()
    for path in [work / "gateway.log", *home.rglob("*.log")]:
        for line in path.read_text(errors="replace").splitlines():
            if m := re.search(r"Retrying API call in \S+ \(attempt \d+/\d+\)|Provider unavailable \(\w+\) — auto-recovery cycle \d+/\d+, retrying in \d+s", line):
                seen.add(m[0])
    print("  Hermes's log:", *sorted(seen), sep="\n    ")
    return {"down": sum(c == 503 for _, c, _, _ in model.answers), "ends": [e for e in read() if e["event"] == "end"],
            "tools": [e for e in read() if e["event"] == "tool"], "ladder": any("auto-recovery" in s for s in seen)}


today, alone = run("today", True), run("no-fallback", False)
checks = {
    "both runs came in through the webhook platform": all(r["tools"] and {(e["platform"], e["user"]) for e in r["tools"]} == {("webhook", "webhook:github-ship")} for r in (today, alone)),
    "both runs met at least three answers of 503": min(today["down"], alone["down"]) >= 3,
    "control: with the refusing fallback the run dies after its first tool call": len(today["tools"]) == 1 and [e["completed"] for e in today["ends"]] == [False],
    "without a fallback Hermes entered its auto-recovery": alone["ladder"],
    "without a fallback the run made its second tool call and completed": len(alone["tools"]) == 2 and [e["completed"] for e in alone["ends"]] == [True],
}
print()
for what, ok in checks.items():
    print("PASS" if ok else "FAIL", what)
sys.exit(0 if all(checks.values()) else 1)
