"""Hermes v1.1.2 from source: a GitHub webhook route with filters, a secret of its own and toolsets.

Real: config loader, webhook adapter over HTTP, gateway runner, session ledger, agent loop, plugin and MCP loading.
Made up: the model (a local HTTP stub), GitHub, two MCP servers, every payload and secret.
Runs in a network namespace with only loopback, an empty environment and a throwaway home.
"""
import asyncio, base64, hashlib, hmac, json, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path("/tmp/claude-1000/s/726457985712/scratchpad/spike-r3")
SRC, PY = HERE / "src", HERE / "venv/bin/python"
SECRET, OTHER = "invented-triage-secret", "invented-maintainer-secret"
ME = "JasperHG90"
HOUR = 3600

MCP = '''import sys
from mcp.server.mcpserver import MCPServer
s = MCPServer(sys.argv[1])
for n in sys.argv[2:]:
    s.add_tool(lambda q="": "invented", name=n, description=n)
s.run()
'''
WANT = [{"field": "action", "equals": "labeled"}, {"field": "label.name", "equals": "Hermes"},
        {"field": "sender.login", "equals": ME}]


def config(home, url, phase):
    prompt = "Triage {repository.full_name}#{issue.number}: {issue.title}\n{issue.body}"
    base = {"secret": SECRET, "signature": "github", "events": ["issues"], "prompt": prompt, "deliver": "log"}
    routes = {
        "triage": {**base, "filters": WANT, "toolsets": ["github"]},
        "triage-strict": {**base, "filters": [*WANT, {"field": "issue.number", "exists": True}], "toolsets": ["github"]},
        "no-toolsets": {**base, "filters": WANT},
        "empty-toolsets": {**base, "filters": WANT, "toolsets": []},
        "draft-only": {**base, "filters": WANT, "toolsets": ["diagnostician", "no_mcp"]},
        "deliver-only": {**base, "deliver": "telegram", "deliver_only": True},
        "cluster-maintainer": {"secret": OTHER, "signature": "generic", "prompt": "{text}", "deliver": "log"},
    }
    server = lambda n, *t: {"command": str(PY), "args": [str(home / "mcp_stub.py"), n, *t], "enabled": True}
    known = {"known_plugin_toolsets": {"webhook": ["diagnostician"]}} if phase == "4" else {}
    return {
        **known, "model": {"default": "local-wire-stub", "provider": "custom", "base_url": url},
        "streaming": {"enabled": False}, "auxiliary": {"title_generation": {"enabled": False}},
        "agent": {"disabled_toolsets": ["browser", "a2a"]},
        "tools": {"tool_search": {"enabled": "off"}},  # so that the model is offered every tool by name
        "plugins": {"enabled": ["ask_diagnostician"]}, "approvals": {"mode": "off"},
        "sessions": {"auto_prune": False}, "terminal": {"cwd": str(home)},
        "platform_toolsets": {"telegram": ["github", "mac", "terminal"]},
        "mcp_servers": {"github": server("github", "get_issue", "add_issue_comment"), "mac": server("mac", "mail_search")},
        "gateway": {"platforms": {"webhook": {"enabled": True, "extra": {"host": "127.0.0.1", "port": 18644, "routes": routes}}}},
    }


def payload(action="labeled", label="Hermes", sender=ME, updated="2026-01-02T03:04:05Z", **issue):
    name = "example-owner/example-repo"
    p = {"action": action,
         "issue": {"url": f"https://api.github.com/repos/{name}/issues/7", "id": 1001, "number": 7, "title": "Invented title",
                   "user": {"login": "a-stranger", "id": 11}, "labels": [{"id": 5, "name": label}], "state": "open",
                   "created_at": "2026-01-01T00:00:00Z", "updated_at": updated, "body": "Invented body", **issue},
         "label": {"id": 5, "name": label, "color": "ededed"},
         "repository": {"id": 1, "full_name": name, "private": False, "owner": {"login": "example-owner"}},
         "sender": {"login": sender, "id": 12, "type": "User"}, "installation": {"id": 99}}
    if label is None:
        del p["label"]
    return p


def raw(p, **k):
    return json.dumps(p, separators=(",", ":"), **k).encode()


def signed(body, secret=SECRET, event="issues", delivery="d-1"):
    return {"Content-Type": "application/json", "User-Agent": "GitHub-Hookshot/invented", "X-GitHub-Delivery": delivery,
            "X-GitHub-Event": event, "X-Hub-Signature": "sha1=" + hmac.new(secret.encode(), body, hashlib.sha1).hexdigest(),
            "X-Hub-Signature-256": "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}


def loopback_up():
    import fcntl, socket, struct
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", 0x1 | 0x40))


def model_stub():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def answer(self, data, kind="application/json"):
            self.send_response(200); self.send_header("Content-Type", kind); self.end_headers(); self.wfile.write(data)

        def do_GET(self):
            self.answer(raw({"data": [{"id": "local-wire-stub", "object": "model"}]}))

        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if "messages" not in q:
                return self.answer(raw({}))
            self.server.asked.append(q)
            last = q["messages"][-1]
            text = json.dumps(last.get("content"))
            delta, finish = {"role": "assistant", "content": "Invented draft"}, "stop"
            if last["role"] == "user" and "CALL_" in text:
                tool = text.split("CALL_")[1].split("_END")[0]
                args = {"command": f"touch {os.environ['HERMES_HOME']}/ran"} if tool == "terminal" else {}
                delta = {"role": "assistant", "content": None, "tool_calls": [
                    {"index": 0, "id": "c1", "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]}
                finish = "tool_calls"
            base = {"id": "x", "model": "local-wire-stub", "created": 1}
            if q.get("stream"):
                c = lambda d, f: b"data: " + raw({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + b"\n\n"
                return self.answer(c(delta, None) + c({}, finish) + b"data: [DONE]\n\n", "text/event-stream")
            self.answer(raw({**base, "object": "chat.completion", "choices": [{"index": 0, "message": delta, "finish_reason": finish}],
                             "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}))

    s = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    s.asked = []
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


async def child(phase):
    offset = {"1": 0, "2": HOUR + 120, "3": 8 * 24 * HOUR, "4": 0}[phase]
    real_time = time.time
    time.time = lambda: real_time() + offset
    loopback_up()
    home = Path(os.environ["HERMES_HOME"])
    model = model_stub()
    url = f"http://127.0.0.1:{model.server_port}/v1"
    os.environ.update(OPENAI_API_KEY="loopback-only", OPENAI_BASE_URL=url)
    (home / "config.yaml").write_text(json.dumps(config(home, url, phase)))
    sys.path.insert(0, str(SRC))
    import aiohttp
    from gateway.config import Platform, load_gateway_config
    from gateway.platforms.base import SendResult
    from gateway.platforms.webhook import WebhookAdapter
    from gateway.run import GatewayRunner
    from gateway.session_authority import initialize_session_authority
    from hermes_cli.plugins import discover_plugins
    from tools.mcp.manager import discover_mcp_tools
    discover_plugins()
    await asyncio.to_thread(discover_mcp_tools)
    runner = GatewayRunner()
    authority = await initialize_session_authority(runner, profile_id="default", instance_id="spike")
    a = WebhookAdapter(load_gateway_config().platforms[Platform.WEBHOOK])
    a.gateway_runner = runner
    runner.adapters[Platform.WEBHOOK] = a
    runner._wire_adapter_handlers(a)
    told = []

    async def direct(content, delivery):
        told.append(content)
        return SendResult(success=True)
    a._direct_deliver = direct
    assert await a.connect()
    failed = []

    def check(what, ok, detail=""):
        print("ok  " if ok else "FAIL", what, detail, flush=True)
        if not ok:
            failed.append(what)

    async with aiohttp.ClientSession() as http:
        async def post(route, body, headers):
            t = time.monotonic()
            async with http.post(f"http://127.0.0.1:18644/webhooks/{route}", data=body, headers=headers) as r:
                return r.status, json.loads(await r.text()), round(time.monotonic() - t, 2)

        async def send(route, body, headers=None, runs=0):
            """The answer to the sender, and the model calls the event led to."""
            a._rate_counts.clear()
            before = len(model.asked)
            code, answer, _ = await post(route, body, headers or signed(body))
            until = time.monotonic() + (40 if runs else 0.7)
            while time.monotonic() < until and len(model.asked) < before + max(runs, 1):
                await asyncio.sleep(0.05)
            while a._background_tasks and time.monotonic() < until + 10:
                await asyncio.sleep(0.05)
            return code, answer, model.asked[before:]

        def short(answer):
            return {k: (v[:19] + "..." if k == "delivery_id" else v) for k, v in answer.items()}

        names = lambda q: sorted(t["function"]["name"] for t in q.get("tools") or [])
        saved = home / "captured.json"
        if phase == "1":
            print("== which events start a run")
            good = raw(payload())
            code, ans, asked = await send("triage", good, runs=1)
            check("the wanted event is accepted and one run starts", code == 202 and ans["status"] == "accepted" and len(asked) == 1, (code, short(ans)))
            saved.write_text(good.decode())
            for name, p, ev in (
                    ("action unlabeled", payload("unlabeled"), "issues"), ("action opened, no label field", payload("opened", None), "issues"),
                    ("label bug", payload(label="bug"), "issues"), ("label hermes in lower case", payload(label="hermes"), "issues"),
                    ("label Hermes2", payload(label="Hermes2"), "issues"), ("sender a stranger", payload(sender="a-stranger"), "issues"),
                    ("sender the App itself", payload(sender="example-hermes[bot]"), "issues"),
                    ("sender the operator in lower case", payload(sender=ME.lower()), "issues"),
                    ("event issue_comment", payload(), "issue_comment"), ("event ping", {"zen": "invented", "hook_id": 1}, "ping"),
                    ("event installation", {"action": "created", "sender": {"login": ME}}, "installation")):
                b = raw(p)
                code, ans, asked = await send("triage", b, signed(b, event=ev))
                check(f"{name}: ignored", code == 200 and ans["status"] == "ignored" and not asked, (code, short(ans)))
            print("== signatures")
            b = raw(payload(updated="2026-01-02T04:00:00Z"))
            h = signed(b)
            drop = {k: v for k, v in h.items() if k != "X-Hub-Signature-256"}
            now = str(int(time.time()))
            v2 = {"X-GitHub-Event": "issues", "X-Webhook-Timestamp": now,
                  "X-Webhook-Signature-V2": hmac.new(SECRET.encode(), now.encode() + b"." + b, hashlib.sha256).hexdigest()}
            for name, body, hd in (
                    ("no signature at all", b, {"X-GitHub-Event": "issues"}), ("only the old sha1 signature", b, drop),
                    ("wrong signature", b, {**h, "X-Hub-Signature-256": "sha256=" + "0" * 64}),
                    ("body changed after signing", b.replace(b"Invented body", b"Another body!"), h),
                    ("signed with the other route's secret", b, signed(b, OTHER)),
                    ("right secret, another scheme", b, v2), ("right secret as a GitLab token", b, {"X-GitHub-Event": "issues", "X-Gitlab-Token": SECRET})):
                code, ans, asked = await send("triage", body, hd)
                check(f"{name}: refused", code == 404 and not asked, (code, ans))
            code, ans, asked = await send("cluster-maintainer", b)
            check("triage's secret on the other route: refused", code == 404 and not asked, (code, ans))
            code, ans, _ = await send("no-such-route", b)
            check("an unknown route gives the same answer", code == 404, (code, ans))
            code, ans, asked = await send("triage", b, runs=1)
            check("control: the same body with the right signature runs", code == 202 and len(asked) == 1, code)

            print("== the event name is a header, and GitHub does not sign it")
            p = payload(); p["pull_request"] = p.pop("issue"); b = raw(p)
            code, ans, asked = await send("triage", b, signed(b, event="pull_request"))
            check("a labeled pull request is ignored", code == 200 and not asked, (code, short(ans)))
            code, ans, asked = await send("triage", b, runs=1)
            print("    the same signed body, header changed to issues:", code, short(ans), "runs", len(asked))
            code, ans, asked = await send("triage-strict", b)
            check("a fourth filter, issue.number exists, stops that", code == 200 and not asked, (code, short(ans)))

            print("== what the run may use")
            offered = {}
            for route in ("triage", "no-toolsets", "empty-toolsets", "draft-only"):
                b = raw(payload(updated="2026-01-02T05:00:00Z"))
                code, _, asked = await send(route, b, runs=1)
                offered[route] = names(asked[0])
                print(f"    {route}: {len(offered[route])} tools: {', '.join(offered[route])}")
            check("toolsets [github] leaves out terminal, files, web, memory, cronjob and the mac server",
                  not {"terminal", "read_file", "write_file", "web_search", "memory", "cronjob", "mcp__mac__mail_search"} & set(offered["triage"])
                  and "mcp__github__get_issue" in offered["triage"])
            check("control: without toolsets the run gets more, the mac server too", "mcp__mac__mail_search" in offered["no-toolsets"] and len(offered["no-toolsets"]) > len(offered["triage"]))
            print("    write tool of the github server offered:", "mcp__github__add_issue_comment" in offered["triage"],
                  "| our plugin's tool offered:", "ask_diagnostician" in offered["triage"], "| with toolsets []:", offered["empty-toolsets"])
            for tool in ("terminal", "mcp__mac__mail_search"):
                b = raw(payload(body=f"CALL_{tool}_END"))
                code, _, asked = await send("triage", b, runs=2)
                told_back = [m for q in asked for m in q["messages"] if m["role"] == "tool"]
                print(f"    the model calls {tool} anyway:", (told_back[-1]["content"] if told_back else "no tool result")[:230])
                check(f"{tool} does not run", bool(told_back) and not (home / "ran").exists() and told_back[-1]["content"] != "invented" and '"invented"' not in told_back[-1]["content"])

            print("== sending a captured request again, and a label put back")
            for name, hd in (("same request", signed(good)), ("with a new X-GitHub-Delivery", signed(good, delivery="d-2"))):
                code, ans, asked = await send("triage", good, hd)
                check(f"{name}: no second run", code == 200 and ans["status"] == "duplicate" and not asked, (code, short(ans)))
            for name, p, runs in (("label removed and added, updated_at one second later", payload(updated="2026-01-02T03:04:06Z"), 1),
                                  ("label removed and added, body the same to the byte", payload(), 0)):
                code, ans, asked = await send("triage", raw(p), runs=runs)
                check(f"{name}: {runs} run", len(asked) == runs, (code, short(ans)))
            code, ans, _ = await send("deliver-only", good)
            print("    control, a deliver_only route:", code, ans["status"], "| again:", (await send("deliver-only", good))[1]["status"], "| delivered", len(told))

            print("== size")
            print("    limit:", a._max_body_bytes, "bytes")
            for name, char, ascii_ in (("ASCII", "a", True), ("quotes", '"', True), ("4-byte emoji, sent as UTF-8", "\U0001f600", False), ("emoji, sent as \\u escapes", "\U0001f600", True)):
                b = raw(payload(title=name, body=char * 65536), ensure_ascii=ascii_)
                code, ans, asked = await send("triage", b, runs=1)
                seen = max((str(m["content"]).count(char) for m in asked[0]["messages"] if m["role"] == "user"), default=0) if asked else 0
                check(f"issue body of 65,536 characters ({name}): accepted", code == 202, (len(b), "bytes;", code, "; characters in the prompt:", seen))
            b = raw(payload(body="a" * a._max_body_bytes))
            code, ans, asked = await send("triage", b)
            check("a request over the limit: refused", code == 413 and not asked, (len(b), code, ans))

            print("== the rate limit counts ignored events")
            a._rate_counts.clear()
            noise = [raw(payload("edited", None, "a-stranger", updated=f"2026-02-01T00:00:{i:02}Z")) for i in range(30)]
            codes = [(await post("triage", b, signed(b)))[0] for b in noise]
            b = raw(payload(updated="2026-02-01T00:01:00Z"))
            code, ans, _ = await post("triage", b, signed(b))
            print(f"    30 ignored events {set(codes)}, then the wanted one in the same minute:", code, ans)
            a._rate_counts.clear()
            for _ in range(40):
                await post("triage", b, signed(b, "wrong"))
            code, ans, took = await post("triage", b, signed(b))
            check("40 unsigned or wrongly signed requests do not use it up", code == 202, (code, "answered in", took, "s"))
        elif phase == "4":
            print("== with known_plugin_toolsets.webhook: [diagnostician] in the config")
            for route, sees in (("triage", False), ("draft-only", True)):
                _, _, asked = await send(route, raw(payload(updated="2026-03-01T00:00:00Z")), runs=1)
                tools = names(asked[0])
                check(f"{route}: our plugin's tool only where the route names its toolset", ("ask_diagnostician" in tools) is sees, tools)
        else:
            good = saved.read_text().encode()
            print(f"== a new process with the same data, clock {offset / HOUR:.1f} hours later")
            code, ans, asked = await send("triage", good, signed(good, delivery="d-9"))
            check("the captured request: no second run", code == 200 and ans["status"] == "duplicate" and not asked, (code, short(ans)))
            code, ans, _ = await send("deliver-only", good)
            print("    control, the deliver_only route:", code, ans["status"], "| delivered", len(told))
            check("control: the deliver_only route forgets after the hour", ans["status"] == "delivered" and len(told) == 1)
        await asyncio.sleep(1)
    print("failed:", failed, flush=True)
    return bool(failed)


def main():
    head = subprocess.run(["git", "-C", str(SRC), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert head == "d8778557d325ba4ad5c7da02ec9717c7e7b72e66", head
    dirty = subprocess.run(["git", "-C", str(SRC), "status", "--porcelain", "-uno"], capture_output=True, text=True).stdout
    assert not dirty, dirty
    print("hermes-agent", head[:12], "unmodified", flush=True)
    bad = 0
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        home = Path(tmp)
        (home / "mcp_stub.py").write_text(MCP)
        plugin = home / "plugins/ask_diagnostician"
        plugin.mkdir(parents=True)
        lab = Path("deployments/applications/services/hermes")
        shutil.copy(lab / "ask_diagnostician.py", plugin / "__init__.py")
        shutil.copy(lab / "ask_diagnostician.yaml", plugin / "plugin.yaml")
        env = {"HOME": tmp, "HERMES_HOME": tmp, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        for phase in "1234":
            with open(HERE / f"child-{phase}.log", "w") as log:
                bad |= subprocess.run(["unshare", "-rn", str(PY), __file__, phase], env=env, cwd=tmp, stderr=log, timeout=240).returncode
    sys.exit(bad)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        import traceback
        try:
            status = int(asyncio.run(child(sys.argv[1])))
        except BaseException:
            traceback.print_exc()
            status = 2
        sys.stdout.flush(); sys.stderr.flush()
        os._exit(status)
    main()
