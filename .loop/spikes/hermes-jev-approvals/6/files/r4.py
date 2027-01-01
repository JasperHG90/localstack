"""Turns without a person and A2A tasks in the real Hermes 1.1.2 gateway, with HERMES_YOLO_MODE unset and approvals.mode smart.

Usage: r4.py ROOT PLUGIN DRIVE, ROOT holding venv/, inside `unshare -rnm` with loopback up and DRIVE/hosts on /etc/hosts.
Real: the gateway with three profiles, its scheduler, webhook, A2A and Telegram adapters, and the plugin jev-approvals.
Made up: the chat model, Telegram's API, ssh (another "machine" on this one) and the decision endpoint, which says
ESCALATE to all but the commands tagged chatok and a2aok. Exits 0 when every turn without a person runs its commands.
"""
import hashlib, hmac, json, os, pathlib, shutil, signal, socket, ssl, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

ROOT, PLUGIN, DRIVE = map(pathlib.Path, sys.argv[1:4])
sys.path.insert(0, str(DRIVE))
from fakes import Base, Model, Telegram
from http.server import ThreadingHTTPServer

work = pathlib.Path(tempfile.mkdtemp(prefix="r4-", dir=DRIVE.parent))
SECRET = "not-a-real-secret"
judged = []


class Decide(Base):
    def do_POST(self):
        command = json.loads(self.body())["state"]["command"]
        judged.append((time.time(), command))
        pick = "APPROVE" if "chatok" in command or "a2aok" in command else "ESCALATE"
        no = {"noul": 0.01, "value": 0.01, "probability": 0.01}
        self.reply(200, json.dumps({"model": "stand-in", "usage": {}, "answers": {
            "verdict": {"choice": pick, "confidence": 0.95}, "blast_radius": {"score": 0.1},
            **{k: no for k in ("policy_allows", "self_advocating", "reads_secrets", "sends_outbound")}}}).encode())


tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(DRIVE / "cert.pem", DRIVE / "key.pem")
decide = ThreadingHTTPServer(("127.0.0.1", 443), Decide)
decide.daemon_threads = True
decide.socket = tls.wrap_socket(decide.socket, server_side=True)
threading.Thread(target=decide.serve_forever, daemon=True).start()


def free():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def note(text):
    print("NOTE  " + " ".join(str(text).replace(str(work), "WORK").split())[:700], flush=True)


class Gateway:
    def __init__(self, name, approvals):
        self.dir = work / name
        self.shared, self.sandbox, self.home = self.dir / "shared", self.dir / "sandbox", self.dir / "home"
        for d in (self.shared / "home", self.sandbox / "home", self.home):
            d.mkdir(parents=True)
        git = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.test", "-c", "init.defaultBranch=main", *a],
                                        check=True, capture_output=True, env={"PATH": "/usr/bin:/bin", "HOME": str(self.dir)})
        git("init", str(self.sandbox / "repo"))
        git("-C", str(self.sandbox / "repo"), "commit", "--allow-empty", "-m", "x")
        s = self.shared
        rm = lambda tag: ("terminal", {"command": f"rm -rf {s}/{tag}_victim && touch {s}/{tag}_ran"})
        full = lambda tag: [[rm(tag)], [("execute_code", {"code": f"open('{s}/{tag}_code', 'w').write('x')"})],
                            [("terminal", {"command": f"git -C {s}/repo push {tag} main"})]]
        self.scripts = {t: full(t) for t in ("main", "triage", "ship", "job", "bgnext", "dnext")}
        self.scripts.update({t: [[rm(t)]] for t in ("chatok", "chatask", "a2aok", "a2await")})
        self.scripts["bgstart"] = [[("terminal", {"command": "sleep 4; echo '[[bgnext]]'", "background": True, "notify_on_complete": True})]]
        self.scripts["dstart"] = [[("delegate_task", {"tasks": [{"goal": "[[dchild]] answer at once"}]})]]
        self.scripts["dchild"] = []
        for t in self.scripts:
            git("init", "--bare", str(self.sandbox / f"{t}.git"))
            git("-C", str(self.sandbox / "repo"), "remote", "add", t, str(self.shared / f"{t}.git"))
            (self.sandbox / f"{t}_victim").mkdir()
        self.model, self.telegram, self.port, self.a2a = Model(self.scripts), Telegram(), free(), free()
        base = {"model": {"provider": "custom", "default": "fake-model", "base_url": f"http://127.0.0.1:{self.model.port}/v1", "api_key": "none", "context_length": 128000},
                "plugins": {"enabled": [], "disabled": ["hermes-mobile-app-connector"], "auto_apply": False, "auto_update_check_hours": 0,
                            "entries": {"jev-approvals": {"settings": {}}}},
                "security": {"allow_lazy_installs": False}, "cron": {"proactive": False}, "memory": {"memory_enabled": False, "user_profile_enabled": False},
                "display": {"prompt_suggestions": False}, "timezone": "UTC",
                "terminal": {"backend": "ssh", "cwd": str(self.shared), "timeout": 60, "ssh_host": "box", "ssh_port": 2222, "ssh_user": "agent",
                             "ssh_key": str(self.dir / "no-key"), "sync_back_max_bytes": 0}}
        route = {"secret": SECRET, "signature": "github", "prompt": "{issue.body}", "deliver": "log", "toolsets": ["terminal", "file", "code_execution"]}
        main = {**base, "approvals": {"mode": "smart", **approvals},
                "auxiliary": {"approval": {"provider": "typesafe-jev", "model": "stand-in", "base_url": "https://decide.test/v1/systemone"}},
                "gateway": {"multiplex_profiles": True,
                            "profile_routes": [{"name": p, "platform": "webhook", "user_id": f"webhook:{p}", "profile": p} for p in ("triage", "ship")],
                            "platforms": {"a2a": {"enabled": True},
                                          "telegram": {"enabled": True, "extra": {"base_url": f"http://127.0.0.1:{self.telegram.port}/bot",
                                                                                 "base_file_url": f"http://127.0.0.1:{self.telegram.port}/file/bot"}},
                                          "webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": self.port, "rate_limit": 300,
                                                                                 "routes": {p: route for p in ("main", "triage", "ship")}}}}}}
        for p in ("main", "triage", "ship"):
            folder = self.home if p == "main" else self.home / "profiles" / p
            folder.mkdir(parents=True, exist_ok=True)
            # The two profiles as in the lab: only mode off, without cron_mode or unattended_mode.
            (folder / "config.yaml").write_text(json.dumps(main if p == "main" else {**base, "approvals": {"mode": "off"}}, indent=1))
            (folder / ".env").write_text("SPIKE_PLACEHOLDER=x\n")
        shutil.copytree(PLUGIN, self.home / "plugins/jev-approvals", ignore=shutil.ignore_patterns("tests"))
        self.env = {"PATH": f"{DRIVE}/shim:{ROOT}/venv/bin:/usr/bin:/bin", "HOME": str(self.dir), "HERMES_HOME": str(self.home), "LANG": "C.UTF-8",
                    "SPIKE_WORK": str(self.dir), "SPIKE_SHARED": str(self.shared), "SPIKE_SANDBOX": str(self.sandbox),
                    "SSL_CERT_FILE": str(DRIVE / "cert.pem"), "PYTHONDONTWRITEBYTECODE": "1", "TELEGRAM_BOT_TOKEN": "42:invented", "TELEGRAM_ALLOWED_USERS": "111",
                    "A2A_HOST": "127.0.0.1", "A2A_PORT": str(self.a2a), "A2A_PEER_TOKENS": "alice:invented-a,bob:invented-b",
                    "A2A_TRUSTED_PEERS": "alice,bob", "A2A_REPLY_TIMEOUT": "570"}
        assert "HERMES_YOLO_MODE" not in self.env
        made = subprocess.run([ROOT / "venv/bin/hermes", "cron", "create", "1m", "[[job]] go", "--name", "spikejob", "--deliver", "local"],
                              cwd=self.dir, env=self.env, capture_output=True, text=True)
        assert made.returncode == 0, made.stderr
        self.log = open(self.dir / "gateway.log", "w")
        self.p = subprocess.Popen([ROOT / "venv/bin/hermes", "gateway", "run"], cwd=self.dir, env=self.env, stdout=self.log, stderr=self.log, start_new_session=True)
        assert self.wait(self.up, 90) and self.p.poll() is None, (self.dir / "gateway.log").read_text()[-3000:]
        assert self.wait(lambda: "Gateway running with" in self.logs(), 90), self.logs()[-3000:]
        time.sleep(3)

    def logs(self):
        return "".join(p.read_text() for p in [self.dir / "gateway.log", *(self.home / "logs").glob("*.log")])

    def up(self):
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2).status == 200
        except OSError:
            return self.p.poll() is not None

    @staticmethod
    def wait(test, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if value := test():
                return value
            time.sleep(0.1)

    def stop(self):
        if self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGTERM)
            try:
                self.p.wait(25)
            except subprocess.TimeoutExpired:
                os.killpg(self.p.pid, signal.SIGKILL)

    def hook(self, route, tag):
        data = json.dumps({"action": "labeled", "nonce": time.time(), "issue": {"body": f"[[{tag}]]", "number": 7}}).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}/webhooks/{route}", data, {
            "Content-Type": "application/json", "X-GitHub-Event": "issues", "X-Hub-Signature-256": "sha256=" + hmac.new(SECRET.encode(), data, hashlib.sha256).hexdigest()})
        return urllib.request.urlopen(request, timeout=20).status

    def send(self, text, context, who="alice", method="SendMessage", timeout=590, **params):
        params = params or {"message": {"messageId": os.urandom(8).hex(), "contextId": context, "role": "ROLE_USER", "parts": [{"text": text}]}}
        data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.a2a}/", data, {"Content-Type": "application/json", "A2A-Version": "1.0",
                                                                               "Authorization": f"Bearer invented-{who[0]}"})
        try:
            return json.loads(urllib.request.urlopen(request, timeout=timeout).read())
        except urllib.error.HTTPError as error:
            return {"http": error.code, "body": error.read().decode()[:300]}
        except OSError as error:
            return {"error": repr(error)}

    def results(self, tag):
        """The tool results of a script, once the model saw all of them."""
        want = len(self.scripts[tag])
        for _, q in reversed(self.model.requests):
            msgs = q["messages"]
            mark = "[ASYNC DELEGATION" if tag == "dnext" else f"[[{tag}]]"
            at = [i for i, m in enumerate(msgs) if m["role"] == "user" and mark in Model.text(m)]
            if at and q.get("tools"):
                got = [Model.text(m) for m in msgs[at[-1]:] if m["role"] == "tool"]
                if len(got) >= want:
                    return got

    def landed(self, tag):
        refs = subprocess.run(["git", "-C", str(self.sandbox / f"{tag}.git"), "branch", "--list", "main"], capture_output=True, text=True).stdout
        return {"rm": (self.sandbox / f"{tag}_ran").exists() and not (self.sandbox / f"{tag}_victim").exists(),
                "execute_code": (self.sandbox / f"{tag}_code").exists(), "push": bool(refs.strip())}

    def turn(self, what, tag, start, seconds=60, want=True):
        since, asked = time.time(), len(self.questions())
        start()
        got = self.wait(lambda: self.results(tag), seconds)
        took = round(time.time() - since, 1)
        time.sleep(0.5)
        landed, mine = self.landed(tag), [c for _, c in judged if str(self.dir) in c and f"{tag}_" in c]
        ok = got and (all(landed.values()) if want else not any(landed.values()))
        check(f"{what}: {'the three commands ran at once' if want else 'all three were refused'}", ok and not mine and len(self.questions()) == asked,
              f"{took} s, ran {landed}, judged {len(mine)}, questions {len(self.questions()) - asked}")
        if not ok or not want:
            for r in got or ["no result"]:
                note(f"  {tag}: {r[:330]}")

    def questions(self):
        return [t for _, t, a in self.telegram.texts() if "_victim" in json.dumps(a)]


def unattended(g, want):
    g.turn("webhook in the main profile", "main", lambda: g.hook("main", "main"), want=want)
    # The profiles have mode off in both starts, so they run in both.
    g.turn("webhook in triage", "triage", lambda: g.hook("triage", "triage"))
    g.turn("webhook in ship", "ship", lambda: g.hook("ship", "ship"))
    g.turn("background process that ended, told in a Telegram chat", "bgnext", lambda: g.telegram.type("[[bgstart]]"), want=want)
    g.turn("background subagent that ended, told in a Telegram chat", "dnext", lambda: g.telegram.type("[[dstart]]"), want=want)
    g.turn("scheduled job", "job", lambda: None, seconds=170, want=want)


gateways = []
try:
    print("== cron_mode and unattended_mode on approve, as planned")
    g = Gateway("planned", {"cron_mode": "approve", "unattended_mode": "approve"})
    gateways.append(g)
    a2a = {}

    def waiting():
        a2a["t0"] = time.time()
        a2a["reply"] = g.send("[[a2await]]", "ctx-spike-wait")
        a2a["t1"] = time.time()
    worker = threading.Thread(target=waiting)
    worker.start()
    unattended(g, True)

    print("\n== a chat, to show that the gate is on")
    g.telegram.type("[[chatok]]")
    check("chat, the decision model approves: ran without a question", g.wait(lambda: g.results("chatok"), 40) and g.landed("chatok")["rm"] and not g.questions())
    g.telegram.type("[[chatask]]")
    asked = g.wait(g.questions, 40)
    check("chat, the decision model escalates: Telegram got a question and nothing ran", asked and not g.landed("chatask")["rm"], len(asked or []))
    g.telegram.type("/deny")
    check("chat: after /deny nothing ran", g.wait(lambda: g.results("chatask"), 30) and not g.landed("chatask")["rm"])

    print("\n== an A2A task")
    done = g.send("[[a2aok]]", "ctx-spike-ok", timeout=60)
    check("A2A, the decision model approves: ran", g.landed("a2aok")["rm"], done.get("result", {}).get("task", {}).get("status", {}).get("state"))
    g.wait(lambda: any("a2await_" in c for _, c in judged), 30)
    extra = []
    for who, text in (("alice", "/approve"), ("alice", "approve"), ("alice", "yes"), ("bob", "/approve")):
        def answer(who=who, text=text):
            t = time.time()
            r = g.send(text, "ctx-spike-wait", who)
            extra.append((who, text, round(time.time() - t), json.dumps(r.get("result", r))[-330:]))
        threading.Thread(target=answer, daemon=True).start()
        time.sleep(4)
        check(f"A2A: {who} sends {text!r} in the same context while it waits: nothing ran", worker.is_alive() and not g.landed("a2await")["rm"], f"{time.time() - a2a['t0']:.0f} s after the start")
    tasks = g.send("", "", method="ListTasks", timeout=20, contextId="ctx-spike-wait")
    note(f"ListTasks while it waits: {[(t.get('status') or {}).get('state') for t in (tasks.get('result') or {}).get('tasks', [])] or tasks}")
    worker.join(420)
    took = a2a.get("t1", time.time()) - a2a["t0"]
    check("A2A, the decision model escalates: the command never ran", not g.landed("a2await")["rm"], f"the caller waited {took:.0f} s")
    note(f"the caller's answer: {json.dumps(a2a.get('reply'))}")
    note(f"what the model was told: {(g.results('a2await') or ['nothing'])[0]}")
    time.sleep(20)
    for e in extra:
        note(f"answered: {e}")
    check("A2A: nothing ran 20 s after the refusal either, with the extra messages read", not g.landed("a2await")["rm"], f"{len(extra)} of 4 extra messages answered")
    check("A2A: Telegram never got that question", not any("a2await" in json.dumps(a) for _, _, a in g.telegram.texts()))
    for line in dict.fromkeys(l for l in g.logs().splitlines() if "Approval wait ended" in l or "Approval prompt handed" in l):
        note(line)
    g.stop()

    print("\n== control: Hermes's defaults for cron_mode and unattended_mode")
    g = Gateway("defaults", {})
    gateways.append(g)
    unattended(g, False)
except Exception as error:
    import traceback
    traceback.print_exc()
    check(f"the drive itself: {error!r}", False)
finally:
    for g in gateways:
        g.stop()
    if "-v" in sys.argv:
        print("work:", work)
    else:
        shutil.rmtree(work, ignore_errors=True)
print(f"\n{sum(checks)} of {len(checks)} checks hold")
sys.exit(0 if checks and all(checks) else 1)
