"""alerts-trigger-diagnosis R1: can an OpenObserve alert start a diagnosis over loopback A2A?

Local docker only, invented credentials and samples. OpenObserve Enterprise at the
digest in the jobspec, and listener.py in its network namespace. Every [critical]
alert of the checkout is created with its own name, description, silence and query,
with pending_period_sec 0 and frequency 1 minute, and fired by invented samples.

Exit 0 iff points 1 to 4 of the risk hold. Point 5 (slow, 5xx) is measured and printed.
"""
import base64, glob, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
P = "spkr1"
O2N, CTRL, LSN, DIAG = f"{P}-o2", f"{P}-control", f"{P}-listener", f"{P}-diag"
ROOT = ("root@example.com", "Complexpass#123")
PORT, CPORT, DPORT = 15621, 15622, 15623
BASE = f"http://127.0.0.1:{PORT}"
A2A_URL = "http://127.0.0.1:18080/a2a/cluster-diagnostician"
IMAGE = re.search(r'image\s*=\s*"(\S+openobserve-enterprise@sha256:\w+)"',
                  open("deployments/applications/services/openobserve.hcl").read()).group(1)
A2A_TEMPLATE = ('{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{'
                '"messageId":"{alert_name}-{alert_trigger_time}","role":"ROLE_USER",'
                '"parts":[{"text":"[{alert_status}] {alert_name}\\n{alert_description}"}]}}}')
ok = []


def chk(name, cond, detail=""):
    ok.append(bool(cond))
    print(f"[{'ok' if cond else 'FAIL'}] {name}: {str(detail)[:1200]}", flush=True)


def info(*a):
    print("INFO", *a, flush=True)


def docker(*a, check=True):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"docker {a[0]} failed: {r.stderr}")
    return r.stdout + r.stderr


def http(url, method="GET", body=None, headers=None, timeout=20):
    req = urllib.request.Request(url, method=method, headers=headers or {},
                                 data=None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode()))
    if body is not None and not req.has_header("Content-type"):
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except Exception as e:
        return None, str(e)


def o2(method, path, body=None, base=BASE):
    tok = base64.b64encode(":".join(ROOT).encode()).decode()
    return http(base + path, method, body, {"Authorization": f"Basic {tok}"})


def start_o2(name, port, loopback):
    env = {"ZO_ROOT_USER_EMAIL": ROOT[0], "ZO_ROOT_USER_PASSWORD": ROOT[1], "ZO_DATA_DIR": "/data/",
           "ZO_LOCAL_MODE": "true", "ZO_TELEMETRY": "false", "RUST_LOG": "info"}
    if loopback:
        env["ZO_SSRF_ALLOW_LOOPBACK"] = "true"
    args = [x for k, v in env.items() for x in ("-e", f"{k}={v}")]
    docker("run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:5080", "--tmpfs", "/data", *args, IMAGE)


def wait(url, name):
    for _ in range(90):
        if http(url, timeout=3)[0] == 200:
            return
        time.sleep(1)
    print(docker("logs", name)[-3000:])
    sys.exit(f"{name} did not start")


def cleanup():
    docker("rm", "-f", "-v", LSN, O2N, CTRL, DIAG, check=False)


# --- invented samples, sent every 15 s
state = {"node_up": 0, "n": 0, "stop": False, "last": None}
NODES = ["orangepi4a:9100", "radxa-dragon-q6a:9100"]


def samples():
    n = state["n"] = state["n"] + 1
    g = []

    def add(name, value, kind="gauge", **labels):
        g.append({"__name__": name, "__type__": kind, "_timestamp": int(time.time()), "value": value, **labels})
    for i in NODES:
        add("up", state["node_up"], job="node", instance=i)
    for j in ("nomad", "consul", "postgres", "seaweedfs", "agentgateway", "openviking", "omlx"):
        add("up", 0, job=j, instance="192.168.2.1:1")
    for i in ("orchestrator", "diagnostician"):
        add("up", 0, job="cluster_maintainer", instance=i)
    add("up", 1, job="prometheus", instance="localhost:9090")
    add("pg_up", 0, job="postgres", instance="x:9187")
    add("omlx_up", 0, job="omlx", instance="x:9101")
    add("omlx_ready", 0, job="omlx", instance="x:9101")
    add("seaweedfs_volumeserver_disk_error_status", 1, instance="x:9327")
    add("agentgateway_requests_total", 5 * n, "counter", upstream_key="ollama_key_second", status="429")
    add("openviking_retrieval_requests_total", 100 * n, "counter", instance="x:1933")
    add("probe_quote", 1, what='say "hi" C:\\new <b>&')
    return g


def feeder():
    while not state["stop"]:
        s, b = o2("POST", "/api/default/ingest/metrics/_json", samples())
        if s != state["last"]:
            state["last"] = s
            info("metrics ingest", s, b[:200])
        time.sleep(15)


def hits():
    lines = docker("logs", LSN, check=False).splitlines()
    return [json.loads(ln[4:]) for ln in lines if ln.startswith("HIT ")]


def create(alert):
    s, b = o2("POST", "/api/v2/default/alerts", alert)
    if s != 200:
        info("create", alert["name"], s, b[:300])
    return s == 200


def named(hit, name):
    return re.search(rf"\[\w+\] {name}\\n", hit.get("body", "")) is not None


def shape(body, name, template):
    """Why body is not the SendMessage request the plan needs, or None."""
    try:
        j = json.loads(body)
    except ValueError as e:
        return f"not JSON: {e}"
    if j.get("jsonrpc") != "2.0" or j.get("method") != "SendMessage" or "id" not in j:
        return "envelope"
    m = j["params"]["message"]
    if m["role"] != "ROLE_USER" or not m["messageId"] or len(m["parts"]) != 1:
        return "message"
    head, _, desc = m["parts"][0]["text"].partition("\n")
    if head not in (f"[firing] {name}", f"[resolved] {name}"):
        return f"head {head!r}"
    if re.search(r"\{\w+\}", desc) or re.search(r"\{\w+\}", m["messageId"]):
        return f"placeholder left: {m['messageId']} {desc}"
    pattern = re.sub(r"\\\{\w+\\\}", ".+?", re.escape(template))
    return None if re.fullmatch(pattern, desc, re.S) else f"description differs: {desc!r}"


def critical():
    out = []
    for f in sorted(glob.glob("deployments/applications/openobserve/alerts/*.json")):
        d = json.load(open(f))
        if isinstance(d, list):
            out += [a for a in d if a["description"].startswith("[critical]")]
    return out


def variant(alert, **k):
    a = json.loads(json.dumps(alert))
    a["pending_period_sec"] = 0
    a["trigger_condition"]["frequency"] = 1
    a["trigger_condition"].update(k.pop("trigger", {}))
    a.update(k)
    return a


def destination(name, url, template, headers, base=BASE):
    return o2("POST", "/api/default/alerts/destinations",
              {"name": name, "type": "http", "method": "post", "url": url, "headers": headers,
               "skip_tls_verify": False, "template": template}, base)


def real_handler(bodies):
    """Replay the bodies OpenObserve sent to the real diagnostician image. Its model is unreachable."""
    d = os.path.join(HERE, "secrets")
    os.makedirs(d, exist_ok=True)
    for n, v in {"callers": "openobserve:invented-token-0123456789\n", "gateway": "invented", "login": "invented"}.items():
        open(f"{d}/{n}", "w").write(v)
        os.chmod(f"{d}/{n}", 0o644)
    env = {"LISTEN_ADDR": ":8080", "PUBLIC_URL": "http://x", "CALLERS_FILE": "/secrets/callers",
           "GATEWAY_TOKEN_FILE": "/secrets/gateway", "PROXY_SOCKET": "/sock/proxy", "MODEL_URL": "http://127.0.0.1:1/v1",
           "MODEL": "fake", "EMBEDDING_MODEL": "fake", "MEMORY_DIR": "/data", "OPENOBSERVE_URL": "http://127.0.0.1:1",
           "OPENOBSERVE_LOGIN_FILE": "/secrets/login"}
    docker("create", "--name", DIAG, "-p", f"127.0.0.1:{DPORT}:8080", "--tmpfs", "/data:mode=1777",
           *[x for k, v in env.items() for x in ("-e", f"{k}={v}")], "cluster-maintainer-diagnostician:local")
    docker("cp", d, f"{DIAG}:/secrets")
    docker("start", DIAG)
    wait(f"http://127.0.0.1:{DPORT}/healthz", DIAG)
    auth = {"Authorization": "Bearer invented-token-0123456789", "Content-Type": "application/json"}

    def send(body, **more):
        return http(f"http://127.0.0.1:{DPORT}/", "POST", body.encode(), {**auth, **more}, timeout=90)
    accepted = {}
    for name, body in bodies.items():
        s, b = send(body, **{"A2A-Version": "1.0"})
        accepted[name] = s == 200 and '"task"' in b and '"error"' not in json.loads(b)
        if not accepted[name] or len(accepted) == 1:
            info("real handler,", name, s, b[:300])
    chk("the real diagnostician's A2A handler takes every body as a task", accepted and all(accepted.values()),
        f"{sum(accepted.values())}/{len(accepted)}")
    one = next(iter(bodies.values()))
    info("control, no A2A-Version:", *send(one)[:2])
    info("control, role USER:", *(str(x)[:200] for x in send(one.replace("ROLE_USER", "USER"), **{"A2A-Version": "1.0"})))


def main():
    cleanup()
    info("image", IMAGE)
    start_o2(O2N, PORT, True)
    start_o2(CTRL, CPORT, False)
    docker("create", "--name", LSN, "--network", f"container:{O2N}", "python:3.13-alpine", "python", "-u", "/listener.py")
    docker("cp", os.path.join(HERE, "listener.py"), f"{LSN}:/listener.py")
    docker("start", LSN)
    wait(f"{BASE}/healthz", O2N)
    wait(f"http://127.0.0.1:{CPORT}/healthz", CTRL)
    time.sleep(5)

    tele = json.loads(open("deployments/applications/openobserve/alerts/telegram.json").read()
                      .replace("__TELEGRAM_CHAT_ID__", "-1001").replace("__TELEGRAM_BOT_TOKEN__", "1:INVENTED"))
    a2a_tpl = {"name": "a2a", "type": "http", "title": "", "body": A2A_TEMPLATE}
    headers = {"Content-Type": "application/json", "A2A-Version": "1.0"}
    for b in (BASE, f"http://127.0.0.1:{CPORT}"):
        for t in (tele["template"], a2a_tpl):
            s, r = o2("POST", "/api/default/alerts/templates", t, b)
            chk(f"template {t['name']}", s == 200, r[:200])
    s, r = destination("diagnostician", A2A_URL, "a2a", headers, f"http://127.0.0.1:{CPORT}")
    info("CONTROL ZO_SSRF_ALLOW_LOOPBACK unset: creating the destination gives", s, r[:300])
    chk("control: without the setting OpenObserve refuses the loopback destination", s is not None and s >= 400, s)
    s, r = destination("diagnostician", A2A_URL, "a2a", headers)
    chk("1 loopback destination is created with ZO_SSRF_ALLOW_LOOPBACK=true", s == 200, f"{s} {r[:200]}")
    destination("telegram", "http://127.0.0.1:18081/bot1:INVENTED/sendMessage", "telegram", {"Content-Type": "application/json"})
    for n, u in (("slow", "http://127.0.0.1:18080/slow"), ("err", "http://127.0.0.1:18080/err"),
                 ("refused", "http://127.0.0.1:18099/none")):
        info("destination", n, destination(n, u, "a2a", headers)[0])

    now = int(time.time() * 1e6)
    info("log ingest", o2("POST", "/api/default/nomad/_json", [{"_timestamp": now, "body": "x", "task": "none"}]))
    threading.Thread(target=feeder, daemon=True).start()
    time.sleep(45)

    both = ["telegram", "diagnostician"]
    crit = critical()
    info(len(crit), "critical alerts:", [a["name"] for a in crit])
    t0 = time.time()
    for a in crit:
        v = variant(a, destinations=both)
        if a["name"] == "PrometheusDown":  # it and ScrapeJobMissing cannot both fire
            v["query_condition"]["promql"] = 'absent_over_time(up{job="prometheus_gone"}[5m])'
            info("PrometheusDown fires on a changed job name; every other query is as in git")
        create(v)
    node = next(a for a in crit if a["name"] == "NodeDown")
    create(variant(node, name="NodeDownSilenceZero", destinations=both, trigger={"silence": 0}))
    quote = {"type": "promql", "promql": "probe_quote > 0", "promql_multi_alert": True,
             "promql_condition": {"column": "value", "operator": ">=", "value": 0}}
    create(variant(node, name="ProbeQuoteInLabel", destinations=both, description="[critical] label {what} end", query_condition=quote))
    create(variant(node, name="ProbeQuoteInDescription", destinations=both, query_condition=quote,
                   description='[critical] run "nomad" in C:\\new\nsecond line'))

    names = [a["name"] for a in crit]
    first = {}
    while time.time() - t0 < 300:
        time.sleep(10)
        hs = hits()
        first = {n: [h for h in hs if named(h, n)] for n in names}
        if all({h["port"] for h in v} == {18080, 18081} for v in first.values()):
            break
    time.sleep(20)
    a2a = [h for h in hits() if h["path"] == "/a2a/cluster-diagnostician"]
    chk("1 the listener was POSTed to", bool(a2a), f"{len(a2a)} POSTs, first +{a2a[0]['t'] - t0:.0f}s" if a2a else "none")
    if a2a:
        info("headers of the first:", a2a[0]["headers"], "body:", a2a[0]["body"])
    low = [{k.lower(): v for k, v in h["headers"].items()} for h in a2a]
    chk("2 A2A-Version 1.0 and Content-Type application/json on every POST",
        a2a and all(h.get("a2a-version") == "1.0" and h.get("content-type") == "application/json" for h in low),
        {(h.get("a2a-version"), h.get("content-type")) for h in low})
    bodies, bad = {}, {}
    for a in crit:
        for h in [h for h in first[a["name"]] if h["port"] == 18080]:
            why = shape(h["body"], a["name"], a["description"])
            bodies.setdefault(a["name"], h["body"])
            if why:
                bad[a["name"]] = why
    chk("3 every [critical] alert was fired and gave a valid SendMessage body", set(bodies) == set(names) and not bad,
        {"fired": len(bodies), "of": len(names), "not fired": sorted(set(names) - set(bodies)), "bad": bad})
    for n in ("NodeDown", "ClusterMaintainerDown", "AgentgatewayProviderDown", "ScrapeJobMissing", "BackupS3Missed"):
        for h in [h for h in first.get(n, []) if h["port"] == 18080]:
            info("BODY", h["body"][:700])
    chk("4 both destinations were called for every alert, each with its own template",
        all(any(h["port"] == p and ('"chat_id"' in h["body"]) == (p == 18081) for h in first[n]) for n in names for p in (18080, 18081)),
        {n: [sum(h["port"] == p for h in first[n]) for p in (18081, 18080)] for n in names})
    for n in ("ProbeQuoteInLabel", "ProbeQuoteInDescription"):
        for h in [h for h in hits() if named(h, n)][:2]:
            try:
                j = json.loads(h["body"])
                got = "parses: " + repr(j.get("text") or j["params"]["message"]["parts"][0]["text"])
            except ValueError as e:
                got = f"DOES NOT PARSE ({e}): {h['body']}"
            info(n, "port", h["port"], got)
    if bodies:
        real_handler(bodies)

    state["node_up"] = 1
    t1 = time.time()
    info("nodes set to up=1")

    def resolved(n):
        return [h for h in hits() if named(h, n) and "[resolved]" in h["body"]]
    while time.time() - t1 < 420 and not all({h["port"] for h in resolved(n)} >= {18080, 18081} for n in ("NodeDown", "NodeDownSilenceZero")):
        time.sleep(10)
    for n in ("NodeDown", "NodeDownSilenceZero"):
        for h in resolved(n):
            info(f"RESOLVED {n} port {h['port']} +{h['t'] - t1:.0f}s", h["body"][:500])
    r = [h for h in resolved("NodeDown") + resolved("NodeDownSilenceZero") if h["port"] == 18080]
    chk("4 a resolved message reaches the second destination and says so", bool(r) and all(shape(h["body"], n, node["description"]) is None
        or "description" in str(shape(h["body"], n, node["description"])) or "placeholder" in str(shape(h["body"], n, node["description"]))
        for h in r for n in ("NodeDown", "NodeDownSilenceZero") if named(h, n)), len(r))

    # --- point 5
    base = variant(next(a for a in crit if a["name"] == "ConsulDown"))
    cases = {"FaultErrLast": ["telegram", "err"], "FaultErrFirst": ["err", "telegram"], "FaultErrOnly": ["err"],
             "FaultRefusedLast": ["telegram", "refused"], "FaultSlowFirst": ["slow", "telegram"], "FaultSlowLast": ["telegram", "slow"],
             "FaultNone": both}
    t2 = time.time()
    for n, d in cases.items():
        create({**base, "name": n, "destinations": d})
    time.sleep(90)
    create({**base, "name": "FaultLater", "destinations": both})
    cases["FaultLater"] = both
    info("FaultLater created +", round(time.time() - t2), "s, while the slow calls hang")
    time.sleep(390)
    hs = hits()
    for n, d in cases.items():
        info(f"FAULT {n} {d} silence={base['trigger_condition']['silence']}:",
             [(f"+{h['t'] - t2:.0f}s", h["path"].split("/")[-1]) for h in hs if h["t"] > t2 and "body" in h and named(h, n)])
    info("slow client gave up after:", [h["after"] for h in hs if h["path"] == "/slow-gave-up"])
    s, b = o2("GET", "/api/v2/default/alerts")
    for a in json.loads(b).get("list", []):
        if a["name"].startswith("Fault"):
            info("stored", {k: a.get(k) for k in ("name", "last_triggered_at", "last_satisfied_at", "last_error", "status") if k in a})
    return 0 if ok and all(ok) else 1


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        state["stop"] = True
        seen = set()
        for ln in docker("logs", O2N, check=False).splitlines():
            ln = re.sub(r"\x1b\[[0-9;]*m", "", ln)
            if re.search(r"notif|destination|Fault", ln, re.I) and re.search(r"WARN|ERROR|retry", ln):
                key = re.sub(r"\d+", "#", ln)
                if key not in seen and len(seen) < 25:
                    seen.add(key)
                    print("O2LOG", ln[:400])
        cleanup()
    print("exit", code)
    sys.exit(code)
