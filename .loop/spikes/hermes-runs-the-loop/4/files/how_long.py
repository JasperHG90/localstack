"""Which settings end a question or a long gate run in Hermes 1.1.2? Shortened: 1 s here is minutes in our config.

Exits 0 only when timeouts.tools.sequential_call does not end a wait that mcp_servers.loopctl allows.
"""

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from rig import HERMES, STAMP, Checks, Rig

check = Checks()
SHORT = {"tools": {"sequential_call": 3, "concurrent_batch": 3}}
# What the question and the gate run take: longer than SHORT, shorter than the server's own limits below.
WAIT = 8


def short(config):
    config["timeouts"] = SHORT


def plain(said):
    """What the tool answered, without the note that Hermes puts around text from outside."""
    found = re.search(r'\{.*\}', " ".join(said.split()))
    said = " ".join(re.sub(r"</?untrusted_tool_result[^>]*>", " ", said).split())
    return found[0][:220] if found else said[-82:]


def late_yes(rig, tag, wait=WAIT):
    """Ask, tap Yes after `wait` seconds, and return what the server and the model got."""
    rig.script(tag)
    rig.chat(tag)
    buttons = rig.buttons(tag)
    rig.until(lambda: False, wait)
    rig.telegram.click("111", buttons[0])
    got = rig.outcome(tag, 10)
    rig.finished(tag)
    return got, plain(rig.model.said(tag))


def gates(rig, tag):
    rig.script(tag, STAMP, {"seconds": WAIT})
    rig.chat(tag)
    rig.outcome(tag, 20)
    rig.finished(tag, 20)
    return plain(rig.model.said(tag))


def documented():
    """The server block of the docs, scaled, under a sequential_call that is shorter than the wait."""
    with Rig("documented", short, bypass=True, clarify=30, server={"timeout": 60, "elicitation": {"timeout": 50}}) as rig:
        got, said = late_yes(rig, "late")
        check("sequential_call 3, server timeout 60: a Yes after 8 s counts", got["event"] == "APPROVED" and "APPROVED" in said, said)
        said = gates(rig, "gates")
        check("sequential_call 3, server timeout 60: a gate run of 8 s ends well", "STAMPED" in said, said)


def no_server_timeout():
    with Rig("no-timeout", short, bypass=True, clarify=30, server={"timeout": None, "elicitation": {"timeout": 50}}) as rig:
        said = gates(rig, "gates")
        check("without mcp_servers.loopctl.timeout, sequential_call 3 does cut the gate run", "timed out" in said, said)
        got, said = late_yes(rig, "late")
        check("and the question", "timed out" in said, f"the model got: {said} | the server: {got['event']} ({got['action']})")


def short_server_timeout():
    with Rig("short-timeout", bypass=True, clarify=30, server={"timeout": 4, "elicitation": {"timeout": 50}}) as rig:
        got, said = late_yes(rig, "late")
        check("server timeout 4 ends the question", "APPROVED" not in said, f"the model got: {said} | the server: {got['event']} ({got['action']})")


def short_elicitation():
    with Rig("short-elicitation", bypass=True, clarify=30, server={"timeout": 60, "elicitation": {"timeout": 1}}) as rig:
        got, said = late_yes(rig, "late")
        check("elicitation.timeout 1 ends the question, as a no", got["event"] == "refused", f"{got['action']} after {got.get('waited')}s")


def idle_limit():
    """Waiting counts as activity: agent.gateway_timeout (1800 s by default) does not end the turn."""

    def change(config):
        config["agent"]["gateway_timeout"] = 35

    with Rig("idle", change, bypass=True, clarify=90) as rig:
        got, said = late_yes(rig, "late", 45)
        check("agent.gateway_timeout 35: a Yes after 45 s counts", got["event"] == "APPROVED" and "APPROVED" in said, said)


def one_at_a_time():
    """A question that waits in the chat holds up every other call to the same server."""
    with Rig("queue", bypass=True, clarify=30) as rig:
        rig.script("open")
        rig.chat("open")
        buttons = rig.buttons("open")
        rig.script("other", STAMP, {"seconds": 0})
        rig.post_webhook("named", "other")
        during = rig.outcome("other", 6)["event"]
        rig.telegram.click("111", buttons[0])
        after = rig.outcome("other", 6)["event"]
        check("note: another session's call waits for the open question, and runs after the answer", (during, after) == ("nothing", "stamped"), f"{during}, then {after}")


READ = """
import json
from approval.clarify_gateway import get_clarify_timeout
from hermes_cli.config import migrate_config
before = get_clarify_timeout()
migrate_config(interactive=False, quiet=True)
print(json.dumps([before, get_clarify_timeout()]))
"""


def clarify(config):
    """agent.clarify_timeout as Hermes reads it, before and after it updates an older config file."""
    home = HERMES / "runs" / f"clarify-{os.urandom(4).hex()}"
    home.mkdir(parents=True)
    (home / "config.yaml").write_text(json.dumps(config))
    env = {"HERMES_HOME": str(home), "HOME": str(home), "PATH": "/usr/bin:/bin", "PYTHONPATH": str(HERMES / "src")}
    done = subprocess.run([sys.executable, "-c", READ], env=env, capture_output=True, text=True, timeout=60, check=False)
    return json.loads(done.stdout.splitlines()[-1]) if done.returncode == 0 else done.stderr[-300:]


def clarify_values():
    check("agent.clarify_timeout when it is not set", clarify({"timezone": "UTC"}) == [90, 90], "90")
    for value in (3600, 3000):
        got = clarify({"agent": {"clarify_timeout": value}})
        check(f"agent.clarify_timeout {value} stays in a file without _config_version, as ours", got == [value, value], got)
    got = clarify({"_config_version": 52, "agent": {"clarify_timeout": 3600}})
    print(f"note agent.clarify_timeout 3600 in a file of _config_version 52, before and after the update: {got}")


def guarded(part):
    try:
        part()
    except Exception as error:  # noqa: BLE001
        check(f"{part.__name__} ran to its end", False, f"{type(error).__name__}: {error}"[:600])


with ThreadPoolExecutor(3) as pool:
    list(pool.map(guarded, (idle_limit, one_at_a_time, documented, no_server_timeout, short_server_timeout, short_elicitation, clarify_values)))
print(f"{check.failed} checks failed")
raise SystemExit(bool(check.failed))
