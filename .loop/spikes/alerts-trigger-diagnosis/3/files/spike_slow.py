"""alerts-trigger-diagnosis R1, point 5: a destination that hangs.

Same local stack as spike_r1.py. Eight alerts name [telegram, slow]; /slow holds its answer
900 s. Then one ordinary alert is created. Exit 0 iff that one reaches the fake Telegram
within 3 minutes while the eight calls hang.
"""
import sys, threading, time
import spike_r1 as m


def main():
    m.cleanup()
    m.start_o2(m.O2N, m.PORT, True)
    m.docker("create", "--name", m.LSN, "--network", f"container:{m.O2N}", "python:3.13-alpine", "python", "-u", "/listener.py")
    m.docker("cp", m.os.path.join(m.HERE, "listener.py"), f"{m.LSN}:/listener.py")
    m.docker("start", m.LSN)
    m.wait(f"{m.BASE}/healthz", m.O2N)
    time.sleep(5)
    m.o2("POST", "/api/default/alerts/templates", {"name": "a2a", "type": "http", "title": "", "body": m.A2A_TEMPLATE})
    for n, u in (("telegram", "http://127.0.0.1:18081/x"), ("slow", "http://127.0.0.1:18080/slow")):
        m.info("destination", n, m.destination(n, u, "a2a", {"Content-Type": "application/json"})[0])
    threading.Thread(target=m.feeder, daemon=True).start()
    time.sleep(40)
    base = m.variant(next(a for a in m.critical() if a["name"] == "ConsulDown"))
    t0 = time.time()
    names = [f"Hang{i}" for i in range(8)]
    for n in names:
        m.create({**base, "name": n, "destinations": ["telegram", "slow"]})
    m.create({**base, "name": "HangSlowFirst", "destinations": ["slow", "telegram"]})
    time.sleep(75)
    slow = [h for h in m.hits() if h["path"] == "/slow"]
    m.info(len(slow), "calls hang after 75 s")
    t1 = time.time()
    m.create({**base, "name": "Ordinary", "destinations": ["telegram"]})

    def tele(n):
        return [round(h["t"] - t0) for h in m.hits() if h["port"] == 18081 and m.named(h, n)]
    while time.time() - t1 < 180 and not tele("Ordinary"):
        time.sleep(5)
    got = tele("Ordinary")
    m.info("ordinary alert created at", round(t1 - t0), "reached Telegram at", got)
    m.chk("an ordinary alert reaches Telegram while the calls hang", got and len(slow) >= 8, f"{len(slow)} hanging")
    while time.time() - t0 < 1080:
        time.sleep(20)
    m.info("client gave up after:", [h["after"] for h in m.hits() if h["path"] == "/slow-gave-up"])
    for n in names[:2] + ["HangSlowFirst", "Ordinary"]:
        m.info(n, "Telegram at", tele(n), "slow at", [round(h["t"] - t0) for h in m.hits() if h["path"] == "/slow" and m.named(h, n)])
    return 0 if all(m.ok) else 1


code = 1
try:
    code = main()
finally:
    m.state["stop"] = True
    lines = [ln for ln in m.docker("logs", m.O2N, check=False).splitlines() if "Hang" in ln or "timeout" in ln.lower() or "timed out" in ln.lower()]
    print("\n".join(ln[:400] for ln in lines[:12]))
    m.cleanup()
sys.exit(code)
