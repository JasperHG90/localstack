"""Spike: can Grafana 11.5.2 chart and alert on OpenObserve traces via Infinity?

Boots openobserve/openobserve:v1.2.0 and grafana/grafana:11.5.2 on one docker
network. Grafana installs yesoreyeram-infinity-datasource 3.7.1 (the newest
release whose grafanaDependency admits 11.5.2) and provisions two Infinity
datasources with basic auth from secureJsonData: one with an allowedHosts
entry, one without. A Grafana-managed alert rule is provisioned on the query.

Checks, each printed PASS/FAIL:
  1. plugin loads, signed
  2. /api/ds/query returns a frame with a time field and a number field whose
     values match the ingested span counts, with start/end from ${__from}/${__to}
  3. /api/v1/eval evaluates the alert query (reduce + threshold)
  4. the provisioned alert rule reaches state firing
  5. what the datasource without allowedHosts does
Exits 0 only when 1-4 pass. Removes containers and network at the end.
"""

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

O2_IMAGE = "openobserve/openobserve:v1.2.0"
GF_IMAGE = "grafana/grafana:11.5.2"
INFINITY = "yesoreyeram-infinity-datasource"
INFINITY_VERSION = "3.7.1"
NET = "spike-inf-net"
O2 = "spike-inf-o2"
GF = "spike-inf-gf"
O2_PORT, GF_PORT = 15392, 13392
USER, PASS = "root@example.com", "Spike-Pass1!"
O2_BASE = f"http://127.0.0.1:{O2_PORT}"
GF_BASE = f"http://127.0.0.1:{GF_PORT}"
O2_AUTH = "Basic " + base64.b64encode(f"{USER}:{PASS}".encode()).decode()
GF_AUTH = "Basic " + base64.b64encode(b"admin:admin").decode()

SQL = ("SELECT histogram(_timestamp, '10 minute') AS t, count(*) AS n "
       "FROM \"default\" GROUP BY t ORDER BY t")
BODY = ('{"query": {"sql": "' + SQL.replace('"', '\\"') + '", '
        '"start_time": ${__from}000, "end_time": ${__to}000, '
        '"from": 0, "size": 10000}}')

DATASOURCES_YAML = f"""apiVersion: 1
datasources:
  - name: OpenObserve traces
    uid: oo-inf
    type: {INFINITY}
    access: proxy
    basicAuth: true
    basicAuthUser: {USER}
    jsonData:
      auth_method: basicAuth
      allowedHosts:
        - http://{O2}:5080
    secureJsonData:
      basicAuthPassword: {PASS}
    editable: false
  - name: OpenObserve traces no allowlist
    uid: oo-inf-open
    type: {INFINITY}
    access: proxy
    basicAuth: true
    basicAuthUser: {USER}
    jsonData:
      auth_method: basicAuth
    secureJsonData:
      basicAuthPassword: {PASS}
    editable: false
"""


def target(ds_uid, ref="A"):
    return {
        "refId": ref,
        "datasource": {"type": INFINITY, "uid": ds_uid},
        "type": "json",
        "source": "url",
        "parser": "backend",
        "format": "timeseries",
        "url": f"http://{O2}:5080/api/default/_search?type=traces",
        "url_options": {
            "method": "POST",
            "body_type": "raw",
            "body_content_type": "application/json",
            "data": BODY,
        },
        "root_selector": "hits",
        "columns": [
            {"selector": "t", "text": "t", "type": "timestamp"},
            {"selector": "n", "text": "n", "type": "number"},
        ],
    }


def alert_data(ds_uid):
    return [
        {"refId": "A", "relativeTimeRange": {"from": 10800, "to": 0},
         "datasourceUid": ds_uid, "model": target(ds_uid)},
        {"refId": "B", "datasourceUid": "__expr__", "relativeTimeRange": {"from": 0, "to": 0},
         "model": {"refId": "B", "type": "reduce", "expression": "A",
                   "reducer": "sum", "datasource": {"type": "__expr__", "uid": "__expr__"}}},
        {"refId": "C", "datasourceUid": "__expr__", "relativeTimeRange": {"from": 0, "to": 0},
         "model": {"refId": "C", "type": "threshold", "expression": "B",
                   "conditions": [{"evaluator": {"type": "gt", "params": [0]}}],
                   "datasource": {"type": "__expr__", "uid": "__expr__"}}},
    ]


def alert_yaml():
    rule = {"apiVersion": 1, "groups": [{
        "orgId": 1, "name": "spike", "folder": "spike", "interval": "10s",
        "rules": [{"uid": "oo-span-count", "title": "OpenObserve span count",
                   "condition": "C", "data": alert_data("oo-inf"),
                   "noDataState": "NoData", "execErrState": "Error", "for": "0s"}]}]}
    return json.dumps(rule, indent=1)  # JSON is valid YAML


def http(base, auth, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Authorization", auth)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def wait(url, what, tries=120):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=2):
                return
        except Exception:
            time.sleep(1)
    raise SystemExit(f"{what} did not become healthy")


def run(*args):
    return subprocess.run(list(args), capture_output=True, text=True)


def cleanup():
    run("docker", "rm", "-f", O2, GF)
    run("docker", "network", "rm", NET)


def ingest(now_us):
    spans, expected = [], {}
    for i in range(60):
        s = now_us - (120 - 2 * i) * 60_000_000
        spans.append({
            "traceId": f"{i + 1:032x}", "spanId": f"{i + 1:016x}",
            "name": "ov_retrieval.fuse_keywords", "kind": 1,
            "startTimeUnixNano": str(s * 1000),
            "endTimeUnixNano": str((s + 5000) * 1000),
            "attributes": [{"key": "ov_retrieval.outcome", "value": {"stringValue": "ran"}}],
            "status": {}})
        b = s - s % 600_000_000
        expected[b] = expected.get(b, 0) + 1
    payload = {"resourceSpans": [{
        "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "openviking"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": spans}]}]}
    st, body = http(O2_BASE, O2_AUTH, "POST", "/api/default/v1/traces", payload)
    print("ingest:", st, body)
    for _ in range(30):
        st, body = http(O2_BASE, O2_AUTH, "POST", "/api/default/_search?type=traces", {"query": {
            "sql": 'SELECT count(*) AS n FROM "default"',
            "start_time": now_us - 4 * 3600 * 1_000_000, "end_time": now_us + 3600 * 1_000_000,
            "from": 0, "size": 10}})
        if st == 200 and body["hits"] and body["hits"][0]["n"] >= 60:
            break
        time.sleep(1)
    print("rows in stream:", body["hits"] if st == 200 else body)
    return expected


def main():
    cleanup()
    tmp = tempfile.mkdtemp()
    prov = os.path.join(tmp, "provisioning")
    os.makedirs(os.path.join(prov, "datasources"))
    os.makedirs(os.path.join(prov, "alerting"))
    with open(os.path.join(prov, "datasources", "oo.yaml"), "w") as f:
        f.write(DATASOURCES_YAML)
    with open(os.path.join(prov, "alerting", "rules.yaml"), "w") as f:
        f.write(alert_yaml())
    os.chmod(tmp, 0o755)
    for root, dirs, files in os.walk(tmp):
        for d in dirs:
            os.chmod(os.path.join(root, d), 0o755)
        for fn in files:
            os.chmod(os.path.join(root, fn), 0o644)

    run("docker", "network", "create", NET)
    subprocess.run(["docker", "run", "-d", "--name", O2, "--network", NET,
                    "-p", f"{O2_PORT}:5080",
                    "-e", f"ZO_ROOT_USER_EMAIL={USER}", "-e", f"ZO_ROOT_USER_PASSWORD={PASS}",
                    "-e", "ZO_DATA_DIR=/data", O2_IMAGE], check=True, capture_output=True)
    # docker cp, not a bind mount: the docker daemon may not see this host's /tmp
    r = subprocess.run(["docker", "create", "--name", GF, "--network", NET,
                        "-p", f"{GF_PORT}:3000",
                        "-e", f"GF_INSTALL_PLUGINS={INFINITY} {INFINITY_VERSION}",
                        "-e", "GF_SECURITY_ADMIN_PASSWORD=admin",
                        GF_IMAGE], capture_output=True, text=True)
    print("grafana create:", r.returncode, r.stderr.strip())
    r = run("docker", "cp", prov + "/.", f"{GF}:/etc/grafana/provisioning/")
    print("docker cp:", r.returncode, r.stderr.strip())
    run("docker", "start", GF)

    wait(O2_BASE + "/healthz", "openobserve")
    now_us = int(time.time() * 1_000_000)
    expected = ingest(now_us)
    wait(GF_BASE + "/api/health", "grafana")
    time.sleep(3)

    results = {}

    st, p = http(GF_BASE, GF_AUTH, "GET", f"/api/plugins/{INFINITY}/settings")
    print("plugin settings:", st, json.dumps({k: p.get(k) for k in
          ("id", "signature", "signatureType", "info")} if st == 200 else p)[:600])
    results["1 plugin loads signed"] = st == 200 and p.get("signature") == "valid"

    st, ds = http(GF_BASE, GF_AUTH, "GET", "/api/datasources/uid/oo-inf")
    print("datasource:", st, json.dumps(ds)[:800])
    if st == 200:
        print("secureJsonFields:", ds.get("secureJsonFields"))

    from_ms = now_us // 1000 - 3 * 3600 * 1000
    to_ms = now_us // 1000 + 600 * 1000
    st, resp = http(GF_BASE, GF_AUTH, "POST", "/api/ds/query",
                    {"from": str(from_ms), "to": str(to_ms), "queries": [target("oo-inf")]})
    print("ds/query:", st, json.dumps(resp)[:1500])
    ok2 = False
    if st == 200:
        frames = resp["results"]["A"].get("frames", [])
        if frames:
            fields = frames[0]["schema"]["fields"]
            vals = frames[0]["data"]["values"]
            print("fields:", [(f["name"], f["type"]) for f in fields])
            col = {f["name"]: v for f, v in zip(fields, vals)}
            got = dict(zip(col.get("t", []), col.get("n", [])))
            want = {b // 1000: n for b, n in expected.items()}
            print("got buckets:", len(got), "want:", len(want), "sum got:", sum(got.values()))
            types = sorted(f["type"] for f in fields)
            ok2 = types == ["number", "time"] and got == want
            if not ok2:
                print("got:", sorted(got.items())[:5], "want:", sorted(want.items())[:5])
    results["2 ds/query time series matches"] = ok2

    st, ev = http(GF_BASE, GF_AUTH, "POST", "/api/v1/eval",
                  {"data": alert_data("oo-inf"), "condition": "C"})
    print("eval:", st, json.dumps(ev)[:1500])
    ok3 = False
    if st == 200:
        c = ev.get("results", {}).get("C", {})
        b = ev.get("results", {}).get("B", {})
        print("B frames:", json.dumps(b.get("frames"))[:400])
        print("C frames:", json.dumps(c.get("frames"))[:400])
        try:
            ok3 = c["frames"][0]["data"]["values"][0][0] == 1 and \
                b["frames"][0]["data"]["values"][0][0] == 60
        except (KeyError, IndexError, TypeError):
            ok3 = False
    results["3 /api/v1/eval fires with sum 60"] = ok3

    state = None
    for _ in range(45):
        st, rules = http(GF_BASE, GF_AUTH, "GET", "/api/prometheus/grafana/api/v1/rules")
        if st == 200:
            for g in rules["data"]["groups"]:
                for r in g["rules"]:
                    if r["name"] == "OpenObserve span count":
                        state = (r["state"], r.get("health"), r.get("lastError"))
        if state and state[0] == "firing":
            break
        time.sleep(2)
    print("provisioned rule state:", state)
    results["4 provisioned rule firing"] = bool(state) and state[0] == "firing"

    st, resp = http(GF_BASE, GF_AUTH, "POST", "/api/ds/query",
                    {"from": str(from_ms), "to": str(to_ms), "queries": [target("oo-inf-open")]})
    print("no-allowlist ds/query:", st, json.dumps(resp)[:800])
    st, h = http(GF_BASE, GF_AUTH, "GET", "/api/datasources/uid/oo-inf-open/health")
    print("no-allowlist health:", st, json.dumps(h)[:400])
    st, h = http(GF_BASE, GF_AUTH, "GET", "/api/datasources/uid/oo-inf/health")
    print("allowlist health:", st, json.dumps(h)[:400])

    logs = run("docker", "logs", GF)
    errs = [ln for ln in (logs.stdout + logs.stderr).splitlines()
            if "infinity" in ln.lower() and ("error" in ln.lower() or "install" in ln.lower())]
    print("grafana infinity log lines:", *errs[:15], sep="\n  ")

    print()
    for k, v in results.items():
        print("PASS" if v else "FAIL", k)
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        cleanup()
    sys.exit(code)
