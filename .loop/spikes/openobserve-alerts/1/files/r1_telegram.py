"""R1: does an OpenObserve Enterprise v1.2.0 http destination POST valid Telegram sendMessage JSON
when row values hold a quote and a newline, and does it send a recovered message?
Local docker only. A fake Telegram API stands in for api.telegram.org; the bot token is invented."""

import json
import pathlib
import subprocess
import sys
import time
import base64
import urllib.error
import urllib.request

O2 = "public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0"
NET, O2N, TGN, PORT = "spk-r1-net", "spk-r1-o2", "spk-r1-tg", 15181
B = f"http://127.0.0.1:{PORT}"
ROOT = ("root@example.com", "Complexpass#123")
FAKE = pathlib.Path(__file__).with_name("fake_telegram.py")
TOKEN = "123456:INVENTED-not-a-token"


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


def posts():
    return [json.loads(l) for l in sh("docker", "logs", TGN, check=False).splitlines() if l.startswith("{")]


def cleanup():
    sh("docker", "rm", "-f", O2N, TGN, check=False)
    sh("docker", "network", "rm", NET, check=False)


cleanup()
sh("docker", "network", "create", NET)
sh("docker", "run", "-d", "--name", TGN, "--network", NET, "-v", f"{FAKE}:/f.py:ro",
   "python:3.12-alpine", "python", "-u", "/f.py", "8081")
# The SSRF guard refuses private IPs; allow only the fake's name. api.telegram.org is public.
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

    tpl = {"chat_id": "-1001", "parse_mode": "HTML", "text": "<b>[{alert_status}] {alert_name}</b>\n{rows}"}
    body = json.dumps(tpl)
    print("template body sent:", body)
    print("POST template", call("POST", "/api/default/alerts/templates", {"name": "tg_html", "type": "http", "body": body}))
    print("POST destination", call("POST", "/api/default/alerts/destinations", {
        "name": "telegram", "type": "http", "method": "post", "template": "tg_html",
        "url": f"http://{TGN}:8081/bot{TOKEN}/sendMessage", "headers": {"Content-Type": "application/json"}}))
    rows = [{"host": "node-qa", "level": "error", "msg": 'disk "sdz" full\nsecond line'},
            {"host": "node-qb", "level": "error", "msg": "amp & lt <tag>"}]
    print("ingest", call("POST", "/api/default/applogs/_json", rows))
    alert = {"name": "disk_full_inv", "stream_type": "logs", "stream_name": "applogs", "is_real_time": False,
             "query_condition": {"type": "sql", "sql": "SELECT host, msg FROM \"applogs\" WHERE level = 'error'"},
             "trigger_condition": {"period": 1, "operator": ">=", "threshold": 1, "frequency": 1,
                                   "frequency_type": "minutes", "silence": 0},
             "destinations": ["telegram"], "enabled": True, "description": "invented",
             "row_template": "{host}: {msg}", "notify_on_recovery": True}
    print("POST alert", call("POST", "/api/v2/default/alerts", alert))

    t0 = time.time()
    while not posts() and time.time() - t0 < 150:
        time.sleep(3)
    first = posts()
    if not first:
        print(sh("docker", "logs", O2N, check=False)[-3000:])
        sys.exit("no notification reached the fake")
    print(f"first POST after {time.time() - t0:.0f}s")

    # Rows age out of the 1-minute period; wait for a recovered message.
    t1 = time.time()
    while time.time() - t1 < 200:
        if any("firing" not in p["body"].split("</b>")[0] for p in posts()):
            break
        time.sleep(5)

    ok_json, labels = False, False
    for i, p in enumerate(posts()):
        print(f"--- POST {i}: path={p['path']} content-type={p['ctype']}")
        print("raw body:", p["body"])
        try:
            j = json.loads(p["body"])
        except ValueError as e:
            print("INVALID JSON:", e)
            continue
        print("parsed text repr:", repr(j.get("text")))
        if "firing" in j.get("text", ""):
            ok_json = ok_json or (j.get("chat_id") == "-1001" and j.get("parse_mode") == "HTML"
                                  and p["path"] == f"/bot{TOKEN}/sendMessage")
            labels = labels or all(h in j["text"] for h in ("node-qa", "node-qb", "disk_full_inv"))
            t = j["text"]
            print("  quote arrives as bare \" :", 'disk "sdz"' in t, "| as \\\" :", 'disk \\"sdz\\"' in t)
            print("  newline arrives as real newline:", "full\nsecond" in t, "| as literal \\n:", "full\\nsecond" in t)
            print("  HTML-unsafe '<tag>' passed raw (Telegram HTML parser would reject):", "<tag>" in t,
                  "| '&' raw:", " & " in t)
    statuses = [json.loads(p["body"]).get("text", "").split("]")[0] for p in posts()]
    print("statuses seen:", statuses)
    print("recovered message sent:", any("firing" not in s for s in statuses))
    s, b = call("GET", "/api/v2/default/alerts")
    print("alert list:", b[:600])
    print(f"RESULT valid_json_to_fake={ok_json} labels_in_text={labels}")
    sys.exit(0 if ok_json and labels else 1)
finally:
    cleanup()
