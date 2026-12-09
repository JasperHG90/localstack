"""R4 (rerun of spike 2 without the duplicate alert confounding counts): can OpenObserve Enterprise v1.2.0 alerts, destinations and templates be found by name and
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


def bodies():
    out = []
    for l in sh("docker", "logs", "-t", TGN, check=False).splitlines():
        ts, _, rest = l.partition(" ")
        if rest.startswith("{"):
            text = json.loads(json.loads(rest)["body"])["text"]
            out.append((text.split("] ")[1].split("\n")[0], ts))
    return out


def per_alert():
    c = {}
    for n, _ in bodies():
        c[n] = c.get(n, 0) + 1
    return c


def times():
    import datetime
    return [(n, datetime.datetime.fromisoformat(ts[:26] + "+00:00").timestamp()) for n, ts in bodies()]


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

    # Alerts: silence 10 min, so a second message inside the window means the window was reset.
    # A gets a same-body PUT, B is the untouched control, C has suppress_repeats and gets a same-body PUT.
    call("POST", "/api/default/applogs/_json", [{"host": "node-qa", "level": "error", "msg": "invented"}])

    def mk(name, **kw):
        a = {"name": name, "stream_type": "logs", "stream_name": "applogs", "is_real_time": False,
             "query_condition": {"type": "sql", "sql": "SELECT host FROM \"applogs\" WHERE level = 'error'"},
             "trigger_condition": {"period": 30, "operator": ">=", "threshold": 1, "frequency": 1,
                                   "frequency_type": "minutes", "silence": 10},
             "destinations": ["telegram"], "enabled": True, "description": "invented",
             "row_template": "{host}", "notify_on_recovery": False}
        a.update(kw)
        return a

    alerts = {"alert_a": mk("alert_a"), "alert_b": mk("alert_b"), "alert_c": mk("alert_c", suppress_repeats=True)}
    for a in alerts.values():
        print("POST alert", a["name"], call("POST", "/api/v2/default/alerts", a))
    s2, b2 = call("POST", "/api/v2/default/alerts", alerts["alert_a"])
    notes("second POST of alert_a", (s2, b2))
    dup = find_alert("alert_a")
    notes("alert_a ids after second POST", [a["alert_id"] for a in dup])
    if s2 == 200:
        dup_id = json.loads(b2)["id"]
        notes("DELETE duplicate", call("DELETE", f"/api/v2/default/alerts/{dup_id}"))
    ids = {}
    for name in alerts:
        f = find_alert(name)
        check(f"{name} found once by name in list", len(f) == 1, [a["alert_id"] for a in f])
        ids[name] = f[0]["alert_id"]

    def diff(desired, got):
        out = {}
        for k, v in desired.items():
            g = got.get(k)
            if isinstance(v, dict):
                sub = {kk: (vv, (g or {}).get(kk)) for kk, vv in v.items() if (g or {}).get(kk) != vv}
                if sub:
                    out[k] = sub
            elif g != v:
                out[k] = (v, g)
        return out

    for name, a in alerts.items():
        _, full = alert_state(ids[name])
        d = diff(a, full)
        check(f"GET {name} by id round-trips every field sent (a diff finds no change)", not d, d)

    t0 = time.time()
    while per_alert().get("alert_c", 0) + per_alert().get("alert_a", 0) + per_alert().get("alert_b", 0) < 3 \
            and time.time() - t0 < 150:
        time.sleep(3)
    first = per_alert()
    check("each alert fired once", first == {"alert_a": 1, "alert_b": 1, "alert_c": 1}, first)
    time.sleep(20)
    before = {n: alert_state(i)[0] for n, i in ids.items()}
    for name in ("alert_a", "alert_c"):
        s, b = call("PUT", f"/api/v2/default/alerts/{ids[name]}", alerts[name])
        check(f"PUT {name} same body", s == 200, (s, b))
    t_put = time.time()
    time.sleep(150)
    after = {n: alert_state(i)[0] for n, i in ids.items()}
    for n in ids:
        notes(f"{n} last_triggered_at before/after", (before[n]["last_triggered_at"], after[n]["last_triggered_at"]))
    final = per_alert()
    extra = {n: final.get(n, 0) - first.get(n, 0) for n in alerts}
    notes("notifications in the 150 s after the PUTs, per alert", extra)
    notes("notification times (s after PUT)", [(n, round(t - t_put)) for n, t in times() if t > t_put])
    check("control alert_b silent for 150 s (silence window holds without a PUT)", extra["alert_b"] == 0, extra)
    notes("same-body PUT re-notifies alert_a (silence reset)", extra["alert_a"] > 0)
    notes("same-body PUT re-notifies alert_c (suppress_repeats)", extra["alert_c"] > 0)
    print(f"total notifications: {n_posts()}")
    print("RESULT", "all ok" if all(results) else f"{results.count(False)} failed")
    sys.exit(0 if all(results) else 1)
finally:
    cleanup()
