"""Runs inside the image once `hermes gateway run` is up with the api_server
platform on 127.0.0.1:8642. Drives three chat turns (two of conversation A,
the first with a tool loop, one of conversation B) and checks what the stub
saw. Exits 0 only if every tool-bearing (main-loop) call carried a non-empty
conversation header, stable within A and different between A and B."""
import json, sys, urllib.request

KEY = "sk-spike-Qx7Lm2Vn9Rt4Wb8Kc3Pz"
LOG = "/tmp/stub.jsonl"


def stub_lines():
    try:
        return [json.loads(l) for l in open(LOG)]
    except FileNotFoundError:
        return []


def turn(label, messages):
    before = len(stub_lines())
    req = urllib.request.Request(
        "http://127.0.0.1:8642/v1/chat/completions",
        data=json.dumps({"model": "hermes-agent", "messages": messages, "stream": False}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        sid = r.headers.get("X-Hermes-Session-Id")
        body = json.loads(r.read())
    reply = body["choices"][0]["message"]["content"]
    calls = [c for c in stub_lines()[before:] if c["method"] == "POST"]
    print(f"== {label}: X-Hermes-Session-Id={sid!r} reply={reply[:60]!r}")
    for c in calls:
        print("   stub call:", json.dumps(c))
    return sid, calls


a1_sid, a1 = turn("A turn 1 (tool loop)", [{"role": "user", "content": "alpha opening USE-TOOL"}])
a2_sid, a2 = turn("A turn 2", [
    {"role": "user", "content": "alpha opening USE-TOOL"},
    {"role": "assistant", "content": "STUB-BIFROST-REPLY"},
    {"role": "user", "content": "alpha follow-up"}])
b1_sid, b1 = turn("B turn 1", [{"role": "user", "content": "bravo opening"}])

ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg)
    ok &= bool(cond)


main = lambda calls: [c for c in calls if c["has_tools"]]
aux = [c for c in a1 + a2 + b1 if not c["has_tools"]]
check(any(c["answered_with_tool"] for c in a1) and len(main(a1)) >= 2,
      f"A turn 1 ran a tool loop ({len(main(a1))} main calls)")
for label, calls in (("A1", a1), ("A2", a2), ("B1", b1)):
    hdrs = [c["hdr"] for c in main(calls)]
    check(hdrs and all(hdrs), f"{label}: every main call carries a non-empty header {hdrs}")
a_vals = {c["hdr"] for c in main(a1) + main(a2)}
b_vals = {c["hdr"] for c in main(b1)}
check(len(a_vals) == 1, f"conversation A uses one value across turns and tool calls: {a_vals}")
check(len(b_vals) == 1 and not (a_vals & b_vals), f"conversation B differs from A: {b_vals}")
check(a_vals == {a1_sid} == {a2_sid} and b_vals == {b1_sid},
      "header value equals the X-Hermes-Session-Id the gateway returned")
print(f"auxiliary (tool-less) calls: {len(aux)}, headers: {[c['hdr'] for c in aux]}")
print("RESULT", "OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
