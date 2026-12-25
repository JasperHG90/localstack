"""R4: can OpenObserve Enterprise v1.2.0 alerts, destinations and templates be found by name and
updated in place, and does a PUT of an unchanged alert leave its state and silence window alone?
Local docker only, invented data; a fake Telegram API counts notifications."""

import base64
import json
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

O2 = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
NET, O2N, TGN, PORT = "spk-r4-net", "spk-r4-o2", "spk-r4-tg", 15182
B = f"http://127.0.0.1:{PORT}"
ROOT = ("root@example.com", "Complexpass#123")
FAKE = pathlib.Path(__file__).with_name("fake_telegram.py")
results = []


def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"failed: {a}\n{r.stdout}{r.stderr}")
    return r.stdout


def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{ROOT[0]}:{ROOT[1]}".encode()).decode())
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=15) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'ok' if ok else 'FAIL'}] {name}: {str(detail)[:400]}", flush=True)


def notes(name, detail):
    print(f"[note] {name}: {str(detail)[:600]}", flush=True)


def n_posts():
    return sum(1 for l in sh("docker", "logs", TGN, check=False).splitlines() if l.startswith("{"))


def find_alert(name):
    s, b = call("GET", "/api/v2/default/alerts?alert_name_substring=" + urllib.parse.quote(name))
    return [a for a in json.loads(b)["list"] if a["name"] == name]


def alert_state(aid):
    s, b = call("GET", f"/api/v2/default/alerts/{aid}")
    j = json.loads(b)
    return {k: j.get(k) for k in ("last_triggered_at", "last_satisfied_at", "updated_at")}, j


def watch(seconds):
    start = n_posts()
    time.sleep(seconds)
    return n_posts() - start


def cleanup():
    sh("docker", "rm", "-f", O2N, TGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


cleanup()
sh("docker", "network", "create", NET)
sh("docker", "run", "-d", "--name", TGN, "--network", NET, "-v", f"{FAKE}:/f.py:ro",
   "python:3.12-alpine", "python", "-u", "/f.py", "8081")
sh("docker", "run", "-d", "--name", O2N, "--network", NET, "-p", f"{PORT}:5080",
   "-e", f"ZO_ROOT_USER_EMAIL={ROOT[0]}", "-e", f"ZO_ROOT_USER_PASSWORD={ROOT[1]}",
   "-e", f"ZO_SSRF_ALLOWED_HOSTS={TGN}", "-e", "ZO_ALERT_SCHEDULE_INTERVAL=10",
   "-e", "ZO_SCHEDULER_WATCH_INTERVAL=10", O2)
try:
    for _ in range(90):
        try:
            if urllib.request.urlopen(B + "/healthz", timeout=3).status == 200:
                break
        except Exception:
            time.sleep(1)
    print("image:", O2)

    # Templates: key is the name in the path.
    tpl = {"name": "tg_plain", "type": "http",
           "body": json.dumps({"chat_id": "-1001", "text": "[{alert_status}] {alert_name}\n{rows}"})}
    print("POST template", call("POST", "/api/default/alerts/templates", tpl))
    s, b = call("POST", "/api/default/alerts/templates", tpl)
    check("second POST of same template name is refused", s and s >= 400, (s, b))
    names = [t["name"] for t in json.loads(call("GET", "/api/default/alerts/templates")[1])]
    check("template name unique after second POST", names.count("tg_plain") == 1, names.count("tg_plain"))
    s, b = call("GET", "/api/default/alerts/templates/tg_plain")
    got = json.loads(b)
    check("GET template by name returns the body sent", s == 200 and got.get("body") == tpl["body"], b)
    s, b = call("PUT", "/api/default/alerts/templates/tg_plain", tpl)
    check("PUT template same body", s == 200, (s, b))

    # Destinations: key is the name in the path.
    dest = {"name": "telegram", "type": "http", "method": "post", "template": "tg_plain",
            "url": f"http://{TGN}:8081/bot123456:INVENTED-not-a-token/sendMessage",
            "headers": {"Content-Type": "application/json"}, "skip_tls_verify": False}
    print("POST destination", call("POST", "/api/default/alerts/destinations", dest))
    s, b = call("POST", "/api/default/alerts/destinations", dest)
    check("second POST of same destination name is refused", s and s >= 400, (s, b))
    ds = [d["name"] for d in json.loads(call("GET", "/api/default/alerts/destinations")[1])]
    check("destination name unique after second POST", ds.count("telegram") == 1, ds.count("telegram"))
    s, b = call("GET", "/api/default/alerts/destinations/telegram")
    got = json.loads(b)
    notes("GET destination as root", b)
    check("GET destination by name (root) returns url and template sent",
          s == 200 and got.get("url") == dest["url"] and got.get("template") == "tg_plain", got.get("url"))
    s, b = call("PUT", "/api/default/alerts/destinations/telegram", dest)
    check("PUT destination same body", s == 200, (s, b))

    # Alert: silence 10 min so a second message inside the window means the window was reset.
    call("POST", "/api/default/applogs/_json", [{"host": "node-qa", "level": "error", "msg": "invented"}])
    alert = {"name": "disk_full_inv", "stream_type": "logs", "stream_name": "applogs", "is_real_time": False,
             "query_condition": {"type": "sql", "sql": "SELECT host FROM \"applogs\" WHERE level = 'error'"},
             "trigger_condition": {"period": 30, "operator": ">=", "threshold": 1, "frequency": 1,
                                   "frequency_type": "minutes", "silence": 10},
             "destinations": ["telegram"], "enabled": True, "description": "invented",
             "row_template": "{host}", "notify_on_recovery": False}
    s, b = call("POST", "/api/v2/default/alerts", alert)
    print("POST alert", s, b)
    s2, b2 = call("POST", "/api/v2/default/alerts", alert)
    found = find_alert("disk_full_inv")
    check("second POST of same alert name is refused", s2 and s2 >= 400, (s2, b2))
    check("alert name unique after second POST (list filtered by name)", len(found) == 1, len(found))
    aid = found[0]["alert_id"]
    print("alert id from list:", aid)

    t0 = time.time()
    while n_posts() == 0 and time.time() - t0 < 150:
        time.sleep(3)
    check("alert fired once", n_posts() == 1, n_posts())
    time.sleep(15)
    before, full = alert_state(aid)
    notes("GET alert by id, keys", sorted(full))
    notes("state before PUT", before)
    extra = watch(70)
    check("silence window holds with no PUT (70 s)", extra == 0, extra)

    s, b = call("PUT", f"/api/v2/default/alerts/{aid}", alert)
    check("PUT alert same body", s == 200, (s, b))
    after, _ = alert_state(aid)
    notes("state after same-body PUT", after)
    check("same-body PUT keeps last_triggered_at", after["last_triggered_at"] == before["last_triggered_at"],
          (before["last_triggered_at"], after["last_triggered_at"]))
    extra = watch(100)
    check("no re-notify within 100 s after same-body PUT", extra == 0, extra)

    changed = dict(alert, description="invented, edited")
    s, b = call("PUT", f"/api/v2/default/alerts/{aid}", changed)
    print("PUT alert changed description", s, b)
    after2, _ = alert_state(aid)
    notes("state after changed PUT", after2)
    notes("notifications within 100 s after changed-body PUT (informational)", watch(100))
    notes("found by name after PUTs", [a["alert_id"] for a in find_alert("disk_full_inv")])
    print(f"total notifications: {n_posts()}")
    print("RESULT", "all ok" if all(results) else f"{results.count(False)} failed")
    sys.exit(0 if all(results) else 1)
finally:
    cleanup()
