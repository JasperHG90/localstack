"""Exercise OpenObserve from inside the sealed network: create a user, ingest
OTLP spans and logs plus a JSON log stream, run searches. Fake data only."""
import base64, json, sys, time, urllib.request

BASE = "http://oo:5080"
AUTH = "Basic " + base64.b64encode(b"root@example.test:FakePass#12345").decode()
phase = sys.argv[1]


def call(method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("authorization", AUTH)
    req.add_header("content-type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()[:300]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
    except Exception as e:
        return 0, str(e)


def search(stream, typ):
    now = int(time.time() * 1e6)
    return call("POST", f"/api/default/_search?type={typ}", {
        "query": {"sql": f'select * from "{stream}"', "start_time": now - 3600_000_000,
                  "end_time": now + 60_000_000, "from": 0, "size": 10}})


if phase == "wait":
    for _ in range(90):
        try:
            with urllib.request.urlopen(BASE + "/healthz", timeout=2) as r:
                if r.status == 200:
                    print("healthz 200")
                    sys.exit(0)
        except Exception:
            pass
        time.sleep(1)
    print("healthz never answered")
    sys.exit(1)

if phase == "exercise":
    print("create user", call("POST", "/api/default/users", {
        "email": "alice.fake@example.test", "password": "AlicePass#12345",
        "role": "admin", "first_name": "Alicefake", "last_name": "Testperson"}))
    ns = time.time_ns()
    spans = {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "zzsvc-fake-orders"}}]},
        "scopeSpans": [{"scope": {"name": "spike"}, "spans": [
            {"traceId": f"{i:032x}", "spanId": f"{i:016x}", "name": f"zzspan-fake-{i}",
             "kind": 1, "startTimeUnixNano": str(ns - 5_000_000), "endTimeUnixNano": str(ns),
             "attributes": [{"key": "zz.secret.attr", "value": {"stringValue": "zzvalue-fake"}}]}
            for i in range(1, 4)]}]}]}
    print("otlp traces", call("POST", "/api/default/v1/traces", spans))
    logs = {"resourceLogs": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "zzsvc-fake-orders"}}]},
        "scopeLogs": [{"scope": {"name": "spike"}, "logRecords": [
            {"timeUnixNano": str(ns), "severityText": "INFO",
             "body": {"stringValue": f"zzlogline-fake {i}"}} for i in range(3)]}]}]}
    print("otlp logs", call("POST", "/api/default/v1/logs", logs,
                            {"stream-name": "zzotlplogs_fake"}))
    print("json logs", call("POST", "/api/default/zzsecret_stream_fake/_json",
                            [{"msg": "zzjsonline-fake", "level": "info"}] * 5))
    time.sleep(8)
    print("search logs", search("zzsecret_stream_fake", "logs"))
    print("search traces", search("default", "traces"))
    print("license", call("GET", "/api/license"))

if phase == "after":
    print("search logs after wait", search("zzsecret_stream_fake", "logs"))
    print("search traces after wait", search("default", "traces"))
    print("license after wait", call("GET", "/api/license"))
    print("config", call("GET", "/config"))
