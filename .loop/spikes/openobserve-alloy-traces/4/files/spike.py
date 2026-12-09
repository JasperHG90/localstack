"""Risk 2 spike: does Alloy v1.19.2 otelcol.exporter.otlphttp + otelcol.auth.basic
land spans in OpenObserve v1.2.0's default traces stream, and does a second
exporter on the same batch processor keep delivering while OpenObserve is
down or answers 401?

Local docker only. Exits 0 only if: at least one endpoint shape lands spans,
and the sink leg delivers in both failure cases.
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

NET = "spike-oo-r2"
OO_IMG = "openobserve/openobserve:v1.2.0"
ALLOY_IMG = "grafana/alloy:v1.19.2"
ROOT_EMAIL = "root@example.com"
ROOT_PW = "Spike-pass_123"
TAG = os.urandom(3).hex()

PIPE = """
otelcol.receiver.otlp "default" {{
  http {{
    endpoint = "0.0.0.0:4320"
  }}
  output {{
    traces = [otelcol.processor.batch.default.input]
  }}
}}

otelcol.processor.batch "default" {{
  output {{
    traces = [otelcol.exporter.otlp.tempo.input, otelcol.exporter.otlphttp.openobserve.input]
  }}
}}

otelcol.exporter.otlp "tempo" {{
  client {{
    endpoint = "sink:4317"
    tls {{
      insecure = true
    }}
  }}
}}

otelcol.auth.basic "openobserve" {{
  username = "{user}"
  password = "{pw}"
}}

otelcol.exporter.otlphttp "openobserve" {{
  client {{
    endpoint = "{endpoint}"
    auth     = otelcol.auth.basic.openobserve.handler
  }}
{extra}
}}
"""

SINK = """
otelcol.receiver.otlp "default" {
  grpc {
    endpoint = "0.0.0.0:4317"
  }
  output {
    traces = [otelcol.exporter.debug.out.input]
  }
}
otelcol.exporter.debug "out" {
  verbosity = "detailed"
}
"""

CONFIGS = {
    # endpoint shape A: base URL, exporter appends /v1/traces
    "base": dict(user=ROOT_EMAIL, pw=ROOT_PW,
                 endpoint="http://openobserve:5080/api/default", extra=""),
    # endpoint shape B: full path in traces_endpoint
    "full": dict(user=ROOT_EMAIL, pw=ROOT_PW,
                 endpoint="http://openobserve:5080",
                 extra='  traces_endpoint = "http://openobserve:5080/api/default/v1/traces"'),
    # 401 case
    "badpw": dict(user=ROOT_EMAIL, pw="wrong-password",
                  endpoint="http://openobserve:5080/api/default", extra=""),
}


def sh(*args, check=True):
    r = subprocess.run(list(args), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args}: {r.stderr}")
    return r.stdout.strip()


def name(n):
    return f"{NET}-{n}"


def cleanup():
    for n in ["openobserve", "sink", "base", "full", "badpw"]:
        sh("docker", "rm", "-f", name(n), check=False)
    sh("docker", "network", "rm", NET, check=False)


def start_alloy(n, cfg, publish=True, extra_args=()):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{n}.alloy")
    with open(path, "w") as f:
        f.write(cfg)
    args = ["docker", "create", "--name", name(n), "--network", NET,
            "--network-alias", n]
    if publish:
        args += ["-p", "127.0.0.1::4320"]
    args += [ALLOY_IMG, "run", "/etc/alloy/config.alloy",
             "--server.http.listen-addr=0.0.0.0:12345",
             "--storage.path=/tmp/alloy", *extra_args]
    sh(*args)
    sh("docker", "cp", path, f"{name(n)}:/etc/alloy/config.alloy")
    sh("docker", "start", name(n))


def port(n, p):
    return sh("docker", "port", name(n), p).split(":")[-1]


def otlp_payload(trace_id, svc):
    now = time.time_ns()
    return {"resourceSpans": [{
        "resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": svc}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": [{
            "traceId": trace_id, "spanId": os.urandom(8).hex(),
            "name": f"spike-{svc}", "kind": 1,
            "startTimeUnixNano": str(now - 50_000_000),
            "endTimeUnixNano": str(now)}]}]}]}


def post(url, body, headers=None, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def send_span(n, svc):
    tid = os.urandom(16).hex()
    st, body = post(f"http://127.0.0.1:{port(n, '4320/tcp')}/v1/traces",
                    otlp_payload(tid, svc))
    print(f"  posted {svc} trace {tid} to {n}: HTTP {st} {body[:80]}")
    return tid


AUTH = "Basic " + base64.b64encode(f"{ROOT_EMAIL}:{ROOT_PW}".encode()).decode()


def oo_has(trace_id, wait=40):
    oo = f"http://127.0.0.1:{port('openobserve', '5080/tcp')}"
    end = time.time_ns() // 1000 + 60_000_000
    q = {"query": {"sql": f"SELECT trace_id, service_name, operation_name FROM \"default\" WHERE trace_id = '{trace_id}'",
                   "start_time": end - 3_600_000_000, "end_time": end,
                   "from": 0, "size": 10}}
    deadline = time.time() + wait
    last = None
    while time.time() < deadline:
        st, body = post(f"{oo}/api/default/_search?type=traces", q,
                        {"Authorization": AUTH})
        last = (st, body[:200])
        if st == 200 and json.loads(body).get("hits"):
            return True, json.loads(body)["hits"]
        time.sleep(3)
    return False, last


def sink_has(trace_id, wait=30):
    deadline = time.time() + wait
    while time.time() < deadline:
        r = subprocess.run(["docker", "logs", name("sink")],
                           capture_output=True, text=True)
        if trace_id in r.stdout + r.stderr:
            return True
        time.sleep(2)
    return False


def alloy_errors(n):
    r = subprocess.run(["docker", "logs", name(n)], capture_output=True, text=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines()
             if "level=error" in l or "level=warn" in l or "Exporting failed" in l]
    return lines[-3:]


def wait_http(url, wait=60):
    deadline = time.time() + wait
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=3)
            return True
        except Exception:
            time.sleep(2)
    return False


def main():
    cleanup()
    sh("docker", "network", "create", NET)
    sh("docker", "run", "-d", "--name", name("openobserve"), "--network", NET,
       "--network-alias", "openobserve", "-p", "127.0.0.1::5080",
       "-e", f"ZO_ROOT_USER_EMAIL={ROOT_EMAIL}",
       "-e", f"ZO_ROOT_USER_PASSWORD={ROOT_PW}",
       "-e", "ZO_DATA_DIR=/data", OO_IMG)
    assert wait_http(f"http://127.0.0.1:{port('openobserve', '5080/tcp')}/healthz"), "OO not up"
    start_alloy("sink", SINK, publish=False,
                extra_args=("--stability.level=experimental",))
    for n, c in CONFIGS.items():
        start_alloy(n, PIPE.format(**c))
    for n in CONFIGS:
        assert wait_http(f"http://127.0.0.1:{port(n, '4320/tcp')}/", 60) or True
    time.sleep(8)

    results = {}
    print("== endpoint shapes (OpenObserve up, root login) ==")
    for n in ["base", "full"]:
        tid = send_span(n, f"svc-{n}-{TAG}")
        in_oo, hits = oo_has(tid)
        in_sink = sink_has(tid)
        print(f"  {n}: in OpenObserve default stream={in_oo} hits={hits}")
        print(f"  {n}: in sink leg={in_sink}")
        if not in_oo:
            print(f"  {n} alloy log tail: {alloy_errors(n)}")
        results[n] = (in_oo, in_sink)

    print("== 401: wrong password ==")
    tid = send_span("badpw", f"svc-badpw-{TAG}")
    in_sink_401 = sink_has(tid)
    in_oo_401, _ = oo_has(tid, wait=10)
    print(f"  badpw: in sink leg={in_sink_401}, in OpenObserve={in_oo_401}")
    print(f"  badpw alloy log tail: {alloy_errors('badpw')}")
    # a second batch after the first rejection, to show the leg keeps going
    tid2 = send_span("badpw", f"svc-badpw2-{TAG}")
    in_sink_401b = sink_has(tid2)
    print(f"  badpw second batch: in sink leg={in_sink_401b}")

    print("== OpenObserve stopped ==")
    sh("docker", "stop", name("openobserve"))
    down = []
    for i in range(3):
        n = "full" if i % 2 else "base"
        tid = send_span(n, f"svc-down{i}-{TAG}")
        down.append(sink_has(tid))
        time.sleep(2)
    print(f"  sink leg delivered while OO down: {down}")
    print(f"  base alloy log tail: {alloy_errors('base')}")

    landed = [n for n in ["base", "full"] if results[n][0]]
    ok = bool(landed) and all(r[1] for r in results.values()) \
        and in_sink_401 and in_sink_401b and not in_oo_401 and all(down)
    print(f"== summary: shapes that land in OO: {landed}; "
          f"sink keeps delivering on 401={in_sink_401 and in_sink_401b}, "
          f"on OO down={all(down)}; ok={ok}")
    cleanup()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        cleanup()
        raise
