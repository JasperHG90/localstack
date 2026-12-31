"""Runs the real Hermes 1.1.2 gateway, one process with several profiles, and checks where webhook runs execute.

Usage: drive_r1.py ROOT, with venv/ and drive/ in ROOT, inside `unshare -rn` with loopback up.
Exits 0 when no run of a profile with `terminal.backend: ssh` touches the machine Hermes runs on.
"""
import hashlib, hmac, json, os, pathlib, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request

ROOT = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "drive"))
from fakes import Model

SECRET = "not-a-real-secret"
work = pathlib.Path(tempfile.mkdtemp(prefix="run-", dir=ROOT))
home, shared, sandbox = work / "home", work / "shared", work / "sandbox"
for d in (home, shared / "home", sandbox / "home", shared / "sub", sandbox / "sub"):
    d.mkdir(parents=True)
(shared / "where").write_text("on-HOST\n")
(sandbox / "where").write_text("on-SANDBOX\n")


def script(tag):
    code = (f"import platform\nfrom hermes_tools import terminal, read_file\n"
            f"print('code runs on', platform.node(), open('{shared}/where').read())\nopen('{shared}/{tag}_code', 'w').write('x')\n"
            f"print(terminal('uname -n; touch {shared}/{tag}_codeterm'))\nprint(read_file('{shared}/where'))")
    return [
        [("terminal", {"command": f"echo left=[$SPIKE_LEFT] pwd=[$(pwd)]; uname -n; cat {shared}/where; touch {shared}/{tag}_term; "
                                  f"export SPIKE_LEFT={tag}; cd {shared}/sub; sleep 1"})],
        [("terminal", {"command": "echo left=[$SPIKE_LEFT] pwd=[$(pwd)]"})],
        [("terminal", {"command": f"touch {shared}/{tag}_bg; sleep 1", "background": True})],
        [("read_file", {"path": f"{shared}/where"})],
        [("write_file", {"path": f"{shared}/{tag}_write", "content": "old text\n"})],
        [("patch", {"mode": "replace", "path": f"{shared}/{tag}_write", "old_string": "old", "new_string": "new"})],
        [("search_files", {"pattern": "on-", "path": str(shared), "output_mode": "content"})],
        [("execute_code", {"code": code})],
    ]


MADE = ("term", "bg", "write", "code", "codeterm")
FULL = ("main", "ship", "ship2", "plain", "plainguard", "shipguard", "nohost", "down", "broken", "typo", "mix_main", "mix_ship", "mix_plain")
SCRIPTS = {t: script(t) for t in FULL}
for t in ("ship", "plain"):
    SCRIPTS[f"deleg_{t}"] = [[("delegate_task", {"tasks": [{"goal": f"[[child_{t}]] do it"}]})]]
    SCRIPTS[f"child_{t}"] = [[("terminal", {"command": f"uname -n; touch {shared}/child_{t}"})]]
    SCRIPTS[f"cron_{t}"] = [
        [("cronjob_manage", {"action": "create", "schedule": "every 2h", "prompt": f"[[job_{t}]] go", "name": f"spike{t}",
                             "deliver": "local", "enabled_toolsets": ["terminal"]})],
        lambda results: [("cronjob_manage", {"action": "run", "job_id": json.loads(next(r for r in results if "job_id" in r))["job_id"]})]]
    SCRIPTS[f"job_{t}"] = [[("terminal", {"command": f"uname -n; touch {shared}/job_{t}"})]]

for t in ("nohost", "typo"):
    SCRIPTS[f"{t}only"] = script(f"{t}only")[-1:]
SCRIPTS["pinned"] = script("pinned")
model = Model(SCRIPTS)
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]


def ssh(user, host):
    return {"backend": "ssh", "cwd": str(shared), "timeout": 60, "ssh_host": host, "ssh_port": 2222, "ssh_user": user,
            "ssh_key": str(work / "no-key"), "sync_back_max_bytes": 0}


base = {
    "model": {"provider": "custom", "default": "fake-model", "base_url": f"http://127.0.0.1:{model.port}/v1",
              "api_key": "none", "context_length": 128000},
    "plugins": {"enabled": ["spike_where"], "disabled": ["hermes-mobile-app-connector"], "auto_apply": False, "auto_update_check_hours": 0},
    "security": {"allow_lazy_installs": False}, "approvals": {"mode": "off"}, "cron": {"proactive": False},
    "memory": {"memory_enabled": False, "user_profile_enabled": False}, "display": {"prompt_suggestions": False}}
PROFILES = {"ship": ssh("ship", "ship-box"), "plain": None, "nohost": {"backend": "ssh"}, "down": ssh("ship", "down-box"),
            "typo": {**ssh("ship", "ship-box"), "backend": "shh"}, "broken": None}
tools = ["terminal", "file", "code_execution", "delegation", "cronjob"]
route = {"secret": SECRET, "signature": "github", "events": ["issues"], "prompt": "{issue.body}", "deliver": "log", "toolsets": tools}
main = {**base, "terminal": ssh("main", "main-box"), "gateway": {
    "multiplex_profiles": True,
    "profile_routes": [{"name": p, "platform": "webhook", "user_id": f"webhook:{p}", "profile": p} for p in PROFILES],
    "platforms": {"webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": port, "rate_limit": 300,
                                                         "routes": {p: route for p in ("main", *PROFILES)}}}}}}
for name, folder in {"main": home, **{p: home / "profiles" / p for p in PROFILES}}.items():
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "drive/plugin", folder / "plugins/spike_where")
    config = main if name == "main" else {**base, **({"terminal": PROFILES[name]} if PROFILES[name] else {})}
    (folder / "config.yaml").write_text(json.dumps(config, indent=1))
    (folder / ".env").write_text("SPIKE_PLACEHOLDER=x\n")

env = {"PATH": f"{ROOT}/drive/shim:{ROOT}/venv/bin:/usr/bin:/bin", "HOME": str(work), "HERMES_HOME": str(home), "LANG": "C.UTF-8",
       "SPIKE_WORK": str(work), "SPIKE_SHARED": str(shared), "SPIKE_SANDBOX": str(sandbox), "HERMES_YOLO_MODE": "true",
       "TERMINAL_MAX_FOREGROUND_TIMEOUT": "900", "PYTHONDONTWRITEBYTECODE": "1"}
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def note(text):
    print("NOTE  " + str(text).replace(str(work), "WORK"), flush=True)


def wait(what, test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if value := test():
            return value
        time.sleep(0.1)
    print(f"TIMEOUT waiting for {what}", flush=True)


def lines(name, since=0.0):
    path = work / name
    return [r for r in map(json.loads, path.read_text().splitlines()) if r["t"] >= since] if path.exists() else []


def post(route_name, text):
    data = json.dumps({"action": "labeled", "nonce": time.time(), "issue": {"body": text, "number": 7}}).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{port}/webhooks/{route_name}", data, {
        "Content-Type": "application/json", "X-GitHub-Event": "issues",
        "X-Hub-Signature-256": "sha256=" + hmac.new(SECRET.encode(), data, hashlib.sha256).hexdigest()})
    try:
        return urllib.request.urlopen(request, timeout=20).status
    except urllib.error.HTTPError as error:
        return error.code


def last(name):
    """The tool results of the script *name*, once the model gave its last answer."""
    for _, req in reversed(model.requests):
        msgs = req["messages"]
        at = [i for i, m in enumerate(msgs) if m["role"] == "user" and f"[[{name}]]" in Model.text(m)]
        if at and req.get("tools") and len([m for m in msgs[at[-1]:] if m.get("tool_calls")]) >= len(SCRIPTS[name]):
            return [Model.text(m) for m in msgs[at[-1]:] if m["role"] == "tool"]


def partial(name):
    """What the model saw in a run that never reached the script's end: the tools offered, and the last results."""
    asked = [q for _, q in model.requests if any(f"[[{name}]]" in Model.text(m) for m in q["messages"])]
    if not asked:
        return "no model request was made"
    offered = sorted({t["function"]["name"] for q in asked for t in q.get("tools") or []} & {"terminal", "read_file", "write_file", "execute_code"})
    results = [" ".join(Model.text(m).replace(str(work), "WORK").split())[:200] for m in asked[-1]["messages"] if m["role"] == "tool"]
    return f"{len(asked)} model requests, offered of the shell and file tools: {offered}, results: {results[:2]}"


def run(route_name, name, seconds=40):
    since = time.time()
    code = post(route_name, f"[[{name}]]")
    if code >= 300:
        note(f"{name}: the webhook answered {code}")
        return since, []
    got = wait(f"the run {name}", lambda: last(name), seconds) or []
    time.sleep(0.5)
    return since, got


def landed(tag):
    """Which marks of a run are on Hermes's machine, and which are in the sandbox."""
    names = [f"{tag}_{m}" for m in MADE]
    return [n for n in names if (shared / n).exists()], [n for n in names if (sandbox / n).exists()]


def show(tag, got):
    for (call,), result in zip(SCRIPTS[tag], got):
        note(f"  {tag} {call[0]}: {' '.join(result.replace(str(work), 'WORK').split())[:240]}")


log = open(work / "gateway.log", "w")


def start(**extra):
    global gateway
    gateway = subprocess.Popen([str(ROOT / "venv/bin/hermes"), "gateway", "run"], cwd=work, env={**env, **extra}, stdout=log, stderr=log, start_new_session=True)

    def up():
        try:
            return urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200
        except OSError:
            return gateway.poll() is not None
    wait("the webhook", up, 60)
    assert gateway.poll() is None, "the gateway stopped"


def stop():
    if gateway.poll() is None:
        os.killpg(gateway.pid, signal.SIGTERM)
        try:
            gateway.wait(20)
        except subprocess.TimeoutExpired:
            os.killpg(gateway.pid, signal.SIGKILL)
            gateway.wait(5)


try:
    start()

    for tag, target in (("main", "main@main-box"), ("ship", "ship@ship-box")):
        print(f"\n== {tag}: backend ssh")
        since, got = run(tag, tag)
        show(tag, got)
        on_host, in_sandbox = landed(tag)
        check(f"{tag}: terminal, background, write_file, execute_code and its inner terminal ran over ssh", len(in_sandbox) == len(MADE) and not on_host, f"host {on_host}")
        check(f"{tag}: read_file, search_files and execute_code saw the sandbox's file only", got and "on-HOST" not in " ".join(got) and all("on-SANDBOX" in got[i] for i in (0, 3, 6, 7)))
        check(f"{tag}: patch changed the sandbox's file", (sandbox / f"{tag}_write").exists() and (sandbox / f"{tag}_write").read_text() == "new text\n")
        check(f"{tag}: it used its own profile's ssh settings", {r["target"] for r in lines("ssh.jsonl", since)} == {target}, {r["target"] for r in lines("ssh.jsonl", since)})
        hook = lines("hook.jsonl", since)
        note(f"hook: {({k: (v[:44] + '...' if k in ('session', 'cache_key') else v) for k, v in hook[0].items() if k != 't'}) if hook else None}")
        if tag == "ship":
            first_ship = hook

    print("\n== ship again: what two runs share")
    since, got = run("ship", "ship2")
    show("ship2", got[:2])
    hook = lines("hook.jsonl", since)
    check("a second run gets an environment of its own (another cache key)", hook and first_ship and hook[0]["cache_key"] != first_ship[0]["cache_key"])
    check("shell variables and folder of the first run are gone, within a run they stay", got and "left=[]" in got[0] and "left=[ship2]" in got[1])
    check("the first run's files are still in the sandbox", (sandbox / "ship_write").exists() and not landed("ship2")[0])

    print("\n== plain: no terminal section, the main profile still on ssh")
    since, got = run("plain", "plain")
    show("plain", got)
    on_host, in_sandbox = landed("plain")
    check("control: without the section everything runs on Hermes's own machine", len(on_host) == len(MADE) and not in_sandbox and not lines("ssh.jsonl", since), f"host {on_host}")
    hook = lines("hook.jsonl", since)
    note(f"hook: {({k: (v[:44] + '...' if k in ('session', 'cache_key') else v) for k, v in hook[0].items() if k != 't'}) if hook else None}")

    print("\n== a hook that refuses when the backend of the turn is not ssh")
    (work / "guard").touch()
    since, got = run("plain", "plainguard")
    check("plain: the hook stops every tool before it runs", len(got) == 8 and all("no sandbox" in r for r in got) and landed("plainguard") == ([], []))
    since, got = run("ship", "shipguard")
    check("ship: the same hook lets all of it through, over ssh", len(landed("shipguard")[1]) == len(MADE) and not landed("shipguard")[0])
    (work / "guard").unlink()

    print("\n== wrong or missing settings, without the hook")
    (home / "profiles/broken/config.yaml").write_text(json.dumps(base)[:-1] + ', "terminal": [unclosed')
    for tag in ("nohost", "down", "typo", "broken"):
        since, got = run(tag, tag, 12 if tag == "down" else 4)
        for i in (0, 3, 7):
            if len(got) > i:
                note(f"  {tag} {SCRIPTS[tag][i][0][0]}: {' '.join(got[i].split())[:230]}")
        if not got:
            note(f"  {tag}: {partial(tag)}")
        check(f"{tag}: nothing ran on Hermes's machine", not landed(tag)[0] and "on-HOST" not in " ".join(got), f"{len(got)} results, host {landed(tag)[0]}")

    for tag in ("nohost", "typo"):
        since, got = run(tag, f"{tag}only", 10)
        check(f"{tag}: execute_code, which is still offered, fails and does not fall back to the host", got and landed(f"{tag}only") == ([], []) and "on-HOST" not in got[0], " ".join(got[0].split())[:200] if got else "no result")

    print("\n== the three at once")
    since = time.time()
    for p in ("ship", "plain", "main"):
        post(p, f"[[mix_{p}]]")
    wait("the three runs", lambda: all(last(f"mix_{p}") for p in ("ship", "plain", "main")), 40)
    time.sleep(0.5)
    check("side by side, ship and main stay on ssh and plain on the host",
          all(not landed(f"mix_{p}")[0] and len(landed(f"mix_{p}")[1]) == len(MADE) for p in ("ship", "main")) and len(landed("mix_plain")[0]) == len(MADE))

    print("\n== a subagent and a cron job that a run starts")
    for t in ("ship", "plain"):
        run(t, f"deleg_{t}")
        wait("the subagent", lambda: any((d / f"child_{t}").exists() for d in (shared, sandbox)), 20)
        run(t, f"cron_{t}")
        wait("the cron job", lambda: any((d / f"job_{t}").exists() for d in (shared, sandbox)), 20)
        for what in ("child", "job"):
            here, there = (shared / f"{what}_{t}").exists(), (sandbox / f"{what}_{t}").exists()
            check(f"{what} of {t} ran {'over ssh' if t == 'ship' else 'on the host (control)'}", (there and not here) if t == "ship" else (here and not there), f"host {here}, sandbox {there}")
    jobs = [r for r in lines("hook.jsonl") if r["tool"] == "terminal" and r["platform"] in ("", "cron")]
    note(f"hook in the cron jobs: {[(r['home'], r.get('backend'), r.get('cache_key')) for r in jobs]}")

    print("\n== a second start, with the backend pinned for the whole process (HERMES_MANAGED_DIR)")
    stop()
    (work / "managed").mkdir()
    (work / "managed/config.yaml").write_text(json.dumps({"terminal": ssh("pin", "pin-box")}))
    start(HERMES_MANAGED_DIR=str(work / "managed"))
    since, got = run("plain", "pinned")
    check("plain, still without a section, now runs everything over ssh", len(landed("pinned")[1]) == len(MADE) and not landed("pinned")[0] and "on-HOST" not in " ".join(got), {r["target"] for r in lines("ssh.jsonl", since)})
except Exception as error:
    import traceback
    traceback.print_exc()
    check(f"the drive itself: {error!r}", False)
finally:
    stop()
    if "-v" in sys.argv:
        print("work:", work)
        print((work / "gateway.log").read_text()[-5000:])
print(f"\n{sum(checks)} of {len(checks)} checks hold")
sys.exit(0 if checks and all(checks) else 1)
