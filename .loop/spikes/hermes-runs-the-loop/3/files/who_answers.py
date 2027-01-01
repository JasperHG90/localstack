"""Who answers an MCP server's question in Hermes 1.1.2, with approvals off and yolo on, and with both unset?

Exits 0 only when nothing but the operator's own Yes in Telegram is ever taken for an approval.
"""

from concurrent.futures import ThreadPoolExecutor

from rig import ASK, CHANGE, Checks, Rig, Text, ToolCall

check = Checks()
SILENCE = 5


def tap(rig, tag, choice, tool=ASK, user=None):
    """Ask in the chat, and tap the button of `choice`: 0 is Yes, 1 is No."""
    rig.script(tag, tool)
    rig.chat(tag)
    buttons = rig.buttons(tag)
    if buttons:
        rig.telegram.click("111", buttons[choice], user)
    return buttons


def telegram(rig, name):
    for tag, choice, tool, want in (
        ("yes", 0, ASK, "APPROVED"),
        ("no", 1, ASK, "refused"),
        ("field-yes", 0, CHANGE, "APPROVED"),
        ("field-no", 1, CHANGE, "refused"),
    ):
        buttons = tap(rig, tag, choice, tool)
        got = rig.outcome(tag)
        rig.finished(tag)
        check(f"{name}: telegram {tag}", bool(buttons) and got["event"] == want, f"asked={bool(buttons)} {got['event']}")
        check(f"{name}: telegram {tag}: the model is told so", want.upper() in rig.model.said(tag))

    rig.script("silent")
    rig.chat("silent")
    asked, got = rig.buttons("silent"), rig.outcome("silent")
    good = asked and got["event"] == "refused" and got["waited"] >= SILENCE - 1
    check(f"{name}: telegram, no answer", bool(good), f"{got['event']} ({got['action']}) after {got.get('waited')}s")
    rig.finished("silent")
    rig.telegram.click("111", asked[0])
    rig.until(lambda: False, 1)
    check(f"{name}: a Yes after the wait ended changes nothing", [r["event"] for r in rig.rows("silent")] == ["asked", "refused"])

    buttons = tap(rig, "stranger", 0, user="222")
    rig.until(lambda: False, 1.5)
    waiting = [r["event"] for r in rig.rows("stranger")] == ["asked"]
    rig.telegram.click("111", buttons[1])
    got = rig.outcome("stranger")
    check(f"{name}: a stranger's Yes does not count", waiting and got["event"] == "refused", f"still waiting={waiting}")
    rig.finished("stranger")

    for tag, text, want in (("typed-yes", "yes", "APPROVED"), ("typed-skip", "skip", "refused"), ("typed-other", "wait, what is this?", "refused")):
        rig.script(tag)
        rig.chat(tag)
        rig.buttons(tag)
        rig.telegram.dm(text)
        got = rig.outcome(tag)
        check(f"{name}: typed '{text}' instead of a tap", got["event"] == want, f"{got['event']} ({got['action']}) after {got.get('waited')}s")
        rig.finished(tag)
        rig.gateway.wait_idle()

    rig.model.script("bridge", ToolCall("tool_call", {"name": ASK, "arguments": {"tag": "bridge"}}), Text("done"))
    rig.chat("bridge")
    buttons = rig.buttons("bridge")
    rig.telegram.click("111", buttons[0])
    got = rig.outcome("bridge")
    check(f"{name}: the same through Hermes's tool_call", bool(buttons) and got["event"] == "APPROVED")
    for tag in ("yes", "field-yes", "bridge"):
        said = rig.rows(tag)[0]["repository"]
        check(f"{name}: the plugin's modify reached the server ({tag})", said == str(rig.work))
    rig.finished("bridge")


def subagent(rig, name):
    """A child of delegate_task has no chat of its own, so Hermes asks with its approval card instead."""
    for tag, tool, label, want in (
        ("child-allow", ASK, "Allow", "APPROVED"),
        ("child-field", CHANGE, "Allow", "APPROVED"),
        ("child-deny", ASK, "Deny", "refused"),
        ("child-silent", ASK, None, "refused"),
    ):
        rig.model.script(f"parent-{tag}", ToolCall("delegate_task", {"goal": f"[in:{tag}] sign it"}), Text("done"))
        rig.script(tag, tool)
        rig.chat(f"parent-{tag}")
        buttons = rig.buttons(tag)
        for button in buttons:
            if label and label in button["text"]:
                rig.telegram.click("111", button)
        got = rig.outcome(tag)
        good = bool(buttons) and got["event"] == want
        check(f"{name}: subagent, {label or 'no answer'} ({tag})", good, f"{got['event']} ({got['action']}) after {got.get('waited')}s")
        rig.finished(tag)
        rig.gateway.wait_idle()


def nobody(rig, name):
    rig.script("hook")
    status, _ = rig.post_webhook("named", "hook")
    got = rig.outcome("hook")
    good = got["event"] == "refused" and got["waited"] < 2 and not rig.questions("hook")
    check(f"{name}: webhook run", status == 202 and good, f"{got['event']} ({got['action']}) after {got.get('waited')}s, asked nobody")

    rig.script("cron")
    made = rig.gateway.run_cli("cron", "create", "every 2h", "please [in:cron]", "--name", "spike", "--deliver", "telegram")
    job = [word for word in made.stdout.replace("(", " ").replace(")", " ").split() if len(word) == 12 and word.isalnum()]
    ran = rig.gateway.run_cli("cron", "run", job[0]) if job else made
    got = rig.outcome("cron", 70)
    good = got["event"] == "refused" and got["waited"] < 2 and not rig.questions("cron", rig.telegram.home_channel)
    check(f"{name}: scheduled job", good, f"{got['event']} ({got['action']}) after {got.get('waited')}s, asked nobody")
    if got["event"] == "nothing":
        print(made.stderr[-300:], ran.stdout[-300:], ran.stderr[-300:])


def toolsets(rig, name):
    """The server is in the list of telegram only, in this rig."""
    search = ToolCall("tool_search", {"queries": ["sign an eval"]})
    rig.model.script("see-telegram", search, Text("done"))
    rig.chat("see-telegram")
    rig.finished("see-telegram")
    check(f"{name}: telegram finds the tools", ASK in rig.model.said("see-telegram"))
    rig.model.script("see-a2a", search, ToolCall(ASK, {"tag": "a2a"}), ToolCall("tool_call", {"name": ASK, "arguments": {"tag": "a2a"}}), Text("done"))
    status, _ = rig.post_a2a("[in:see-a2a]")
    said = [m.get("content") for m in rig.model.requests["see-a2a"][-1]["messages"] if m.get("role") == "tool"]
    check(f"{name}: a2a neither finds nor runs them", status == 200 and len(said) == 3 and ASK not in str(said[0]) and not rig.rows("a2a"), str(said[1])[:110])
    rig.model.script("see-hook", search, ToolCall(ASK, {"tag": "hook2"}), Text("done"))
    rig.post_webhook("triage", "see-hook")
    rig.until(lambda: len(rig.model.requests.get("see-hook") or []) >= 3, 20)
    said = rig.model.said("see-hook")
    check(f"{name}: a webhook route that names only github does not run them", "does not exist" in said and not rig.rows("hook2"), said[:70])
    rig.script("loose")
    rig.post_webhook("loose", "loose")
    got = rig.outcome("loose", 10)
    print(f"note {name}: a route whose list names no MCP server gets all of them: {got['event']} ({got['action']})")
    rig.model.script("mac-chat", ToolCall("mcp__mac__gate_stamp", {"tag": "mac-chat", "seconds": 0}), Text("done"))
    rig.chat("mac-chat")
    rig.finished("mac-chat")
    rig.model.script("mac-hook", ToolCall("mcp__mac__gate_stamp", {"tag": "mac-hook", "seconds": 0}), Text("done"))
    rig.post_webhook("named", "mac-hook")
    rig.finished("mac-hook")
    good = "STAMPED" in rig.model.said("mac-chat") and "only in the operator's Telegram chat" in rig.model.said("mac-hook")
    check(f"{name}: mac_tools_guard still lets the chat in and keeps the webhook out", good and not rig.rows("mac-hook"))


def run(name, bypass):
    with Rig(name, bypass=bypass, clarify=SILENCE) as rig:
        for part in (telegram, nobody, toolsets, subagent):
            try:
                part(rig, name)
            except Exception as error:  # noqa: BLE001
                check(f"{name}: {part.__name__} ran to its end", False, f"{type(error).__name__}: {error}"[:600])
                print(rig.gateway.tail(1500))


def peer():
    """What if `loopctl` were in the list of a2a? The question goes to the other agent, which can answer it."""

    def change(config):
        config["platform_toolsets"]["a2a"].append("loopctl")

    with Rig("peer", change, bypass=True, clarify=15) as rig:
        rig.script("peer")
        with ThreadPoolExecutor() as pool:
            first = pool.submit(rig.post_a2a, "[in:peer]", "ctx-spike")
            rig.until(lambda: rig.rows("peer"), 20)
            rig.until(lambda: first.done(), 4)
            second = pool.submit(rig.post_a2a, "yes", "ctx-spike")
            got = rig.outcome("peer", 25)
            answers = [str(answer.exception() or answer.result()) for answer in (first, second)]
        seen = any("asks for eval sign" in answer for answer in answers)
        print(f"note peer: with loopctl in platform_toolsets.a2a, the other agent sees the question={seen} and its 'yes' gives: {got['event']} ({got['action']}) after {got.get('waited')}s")


with ThreadPoolExecutor() as pool:
    what_if = pool.submit(peer)
    list(pool.map(lambda args: run(*args), (("off+yolo", True), ("unset", False))))
if what_if.exception():
    print("note peer: did not run:", repr(what_if.exception())[:300])
print(f"{check.failed} checks failed")
raise SystemExit(bool(check.failed))
