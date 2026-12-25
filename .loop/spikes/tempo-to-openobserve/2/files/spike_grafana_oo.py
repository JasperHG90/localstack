"""Can Grafana 11.5.2 load OpenObserve's datasource plugin and chart a SQL
aggregate over a traces stream?

Runs OpenObserve v1.2.0 and Grafana 11.5.2 in docker, ingests synthetic OTLP
spans, provisions the plugin datasource, and replays the HTTP calls the
plugin's frontend makes (it has no backend, so Grafana's datasource proxy is
the only path). Exits 0 only if the plugin loads, the datasource provisions,
and the plugin's own request shape returns time-bucketed rows from the traces
stream.
"""

import base64
import os
import io
import json
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.request

PLUGIN_URL = "https://zincsearch-releases.s3.us-west-2.amazonaws.com/zo_gp/zo_gp.tar.gz"
NET = "spike-oo-gf"
OO, GF, GF2 = "spike-oo", "spike-gf", "spike-gf-install"
EMAIL, PASSWORD = "root@example.com", "Complexpass#123"
AUTH = "Basic " + base64.b64encode(f"{EMAIL}:{PASSWORD}".encode()).decode()
GF_AUTH = "Basic " + base64.b64encode(b"admin:admin").decode()


def sh(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{args}: {r.stderr}")
    return r.stdout.strip()


def ip(name):
    return sh("docker", "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", name)


def http(method, url, body=None, auth=AUTH, ctype="application/json"):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", auth)
    if data is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw.decode()[:300]


def wait(url, auth, tries=60, name=None):
    for _ in range(tries):
        try:
            if http("GET", url, auth=auth)[0] == 200:
                return
        except Exception:
            pass
        if name and sh("docker", "inspect", "-f", "{{.State.Status}}", name) != "running":
            raise RuntimeError(sh("docker", "logs", "--tail", "5", name))
        time.sleep(1)
    raise RuntimeError(f"not healthy: {url}")


def spans(now_ns):
    out = []
    for i in range(30):
        start = now_ns - (i * 60 + 5) * 10**9
        out.append({
            "traceId": f"{i + 1:032x}", "spanId": f"{i + 1:016x}",
            "name": "ov_postgres.query", "kind": 3,
            "startTimeUnixNano": str(start), "endTimeUnixNano": str(start + (i + 1) * 10**6),
            "attributes": [{"key": "ov_postgres.rows", "value": {"intValue": str(i % 7)}}],
        })
    return {"resourceSpans": [{
        "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "spike"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": out}],
    }]}


def install_plugin(container):
    raw = urllib.request.urlopen(PLUGIN_URL, timeout=60).read()
    with tempfile.TemporaryDirectory() as d:
        with tarfile.open(fileobj=io.BytesIO(raw)) as t:
            t.extractall(d, filter="data")
        sh("docker", "cp", f"{d}/zo_gp", f"{container}:/var/lib/grafana/plugins/openobserve")
        meta = json.load(open(f"{d}/zo_gp/plugin.json"))
    return meta


def main():
    results = {}
    sh("docker", "network", "create", NET, check=False)
    sh("docker", "run", "-d", "--name", OO, "--network", NET,
       "-e", f"ZO_ROOT_USER_EMAIL={EMAIL}", "-e", f"ZO_ROOT_USER_PASSWORD={PASSWORD}",
       "-e", "ZO_DATA_DIR=/data", "openobserve/openobserve:v1.2.0")
    oo = f"http://{ip(OO)}:5080"
    wait(f"{oo}/healthz", AUTH)

    now_ns = time.time_ns()
    st, body = http("POST", f"{oo}/api/default/v1/traces", spans(now_ns))
    print("ingest", st, body)

    start_us, end_us = (now_ns // 1000) - 3600 * 10**6, (now_ns // 1000) + 60 * 10**6
    for _ in range(30):
        st, body = http("POST", f"{oo}/api/default/_search?type=traces",
                        {"query": {"sql": 'SELECT * FROM "default"', "start_time": start_us,
                                   "end_time": end_us, "size": 1}})
        if st == 200 and body.get("hits"):
            break
        time.sleep(2)
    cols = sorted(body["hits"][0]) if st == 200 and body.get("hits") else body
    print("traces columns", cols)
    rows_col = next((c for c in cols if "rows" in c), None) if isinstance(cols, list) else None

    agg = (f'SELECT histogram(_timestamp, \'5 minute\') AS zo_sql_key, count(*) AS zo_sql_num, '
           f'avg(CAST("{rows_col}" AS BIGINT)) AS avg_rows, approx_percentile_cont(duration, 0.95) AS p95 '
           f'FROM "default" GROUP BY zo_sql_key ORDER BY zo_sql_key')
    req = {"query": {"sql": agg, "sql_mode": "full", "start_time": start_us,
                     "end_time": end_us, "size": 0}}
    for typ in ("traces", "logs"):
        st, body = http("POST", f"{oo}/api/default/_search?type={typ}&search_type=dashboards", req)
        hits = body.get("hits") if isinstance(body, dict) else None
        print(f"OO direct type={typ}", st, "hits:", hits[:3] if hits else body)
        results[f"direct_{typ}"] = bool(hits)

    sh("docker", "create", "--name", GF, "--network", NET,
       "-e", "GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS=openobserve", "grafana/grafana:11.5.2")
    meta = install_plugin(GF)
    print("plugin.json backend/alerting/executable:",
          meta.get("backend"), meta.get("alerting"), meta.get("executable"))
    ds_yaml = (
        "apiVersion: 1\ndatasources:\n  - name: OpenObserve\n    uid: openobserve\n"
        "    type: openobserve\n    access: proxy\n    url: " + oo + "\n"
        "    basicAuth: true\n    basicAuthUser: " + EMAIL + "\n    editable: false\n"
        "    jsonData:\n      timestamp_column: _timestamp\n"
        "    secureJsonData:\n      basicAuthPassword: '" + PASSWORD + "'\n")
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as f:
        f.write(ds_yaml)
    os.chmod(f.name, 0o644)
    sh("docker", "cp", f.name, f"{GF}:/etc/grafana/provisioning/datasources/oo.yml")
    sh("docker", "start", GF)
    gf = f"http://{ip(GF)}:3000"
    wait(f"{gf}/api/health", GF_AUTH, name=GF)
    time.sleep(3)

    st, plug = http("GET", f"{gf}/api/plugins/openobserve/settings", auth=GF_AUTH)
    print("grafana plugin settings", st,
          {k: plug.get(k) for k in ("id", "signature", "backend", "alerting", "info")}
          if isinstance(plug, dict) else plug)
    results["plugin_loaded"] = st == 200
    st, ds = http("GET", f"{gf}/api/datasources/uid/openobserve", auth=GF_AUTH)
    print("provisioned datasource", st, {k: ds.get(k) for k in ("type", "basicAuth", "readOnly")}
          if isinstance(ds, dict) else ds)
    results["ds_provisioned"] = st == 200

    proxy = f"{gf}/api/datasources/proxy/uid/openobserve/api/default"
    st, body = http("GET", f"{proxy}/streams?type=logs&fetchSchema=true", auth=GF_AUTH)
    print("plugin stream list (type=logs)", st, [s["name"] for s in body.get("list", [])]
          if isinstance(body, dict) else body)
    st, body = http("GET", f"{proxy}/streams?type=traces", auth=GF_AUTH)
    print("traces streams via proxy", st, [s["name"] for s in body.get("list", [])]
          if isinstance(body, dict) else body)

    for typ in ("logs", "traces"):
        st, body = http("POST", f"{proxy}/_search?type={typ}&search_type=dashboards", req, auth=GF_AUTH)
        hits = body.get("hits") if isinstance(body, dict) else None
        print(f"via grafana proxy type={typ} (plugin hardcodes logs)", st,
              "hits:", hits[:3] if hits else body)
        results[f"proxy_{typ}"] = bool(hits) and "zo_sql_key" in hits[0]

    st, body = http("POST", f"{gf}/api/ds/query", {
        "from": "now-1h", "to": "now",
        "queries": [{"refId": "A", "datasource": {"uid": "openobserve", "type": "openobserve"},
                     "query": agg, "sqlMode": True, "stream": "default", "organization": "default"}]},
        auth=GF_AUTH)
    print("/api/ds/query (server-side, as alerting would)", st, json.dumps(body)[:400])
    results["server_side_query"] = st == 200 and "error" not in json.dumps(body).lower()

    sh("docker", "run", "-d", "--name", GF2, "-e",
       f"GF_INSTALL_PLUGINS={PLUGIN_URL};openobserve",
       "-e", "GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS=openobserve", "grafana/grafana:11.5.2")
    time.sleep(20)
    logs = subprocess.run(["docker", "logs", GF2], capture_output=True, text=True)
    lines = [l for l in (logs.stdout + logs.stderr).splitlines()
             if "plugin" in l.lower() and ("error" in l.lower() or "install" in l.lower()
                                           or "openobserve" in l.lower())]
    print("GF_INSTALL_PLUGINS with tar.gz URL:", *(lines[:8] or (logs.stdout + logs.stderr).splitlines()[-4:]), sep="\n  ")
    print("container state:", sh("docker", "inspect", "-f", "{{.State.Status}}", GF2))

    print("RESULTS", json.dumps(results))
    return 0 if results["plugin_loaded"] and results["ds_provisioned"] and results["proxy_logs"] else 1


if __name__ == "__main__":
    try:
        code = main()
    finally:
        for c in (GF2, GF, OO):
            subprocess.run(["docker", "rm", "-f", c], capture_output=True)
        subprocess.run(["docker", "network", "rm", NET], capture_output=True)
    raise SystemExit(code)
